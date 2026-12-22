"""Filter, de-duplicate and group records. Produces separate feature and label files.

Everything here is stateless or used purely for grouping; no fitted object reaches a model.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from sklearn.feature_extraction.text import CountVectorizer

from app.services.preprocessing import build_model_text, content_hash, normalize_for_duplicates
from training.common import RAW_FILE, read_raw, workspace, write_json

FIXTURE_FILE = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "tickets_fixture.csv"

SHINGLE_SIZE = 3
NEAR_DUPLICATE_JACCARD = 0.30
TEMPLATE_CONTAINMENT = 0.60
SEMANTIC_COSINE = 0.90
# Shingles in more than this share of records ("i am reaching out") identify the genre,
# not a shared source, so they are ignored when looking for related records.
MAX_SHINGLE_DF = 0.01


def similar_pairs(texts: list[str], max_df: float = MAX_SHINGLE_DF, block: int = 2000) -> pd.DataFrame:
    """All pairs sharing distinctive word shingles, with Jaccard and containment scores."""
    vectorizer = CountVectorizer(
        ngram_range=(SHINGLE_SIZE, SHINGLE_SIZE), binary=True, token_pattern=r"(?u)\b\w+\b", dtype=np.float32
    )
    try:
        matrix = vectorizer.fit_transform(texts).tocsc()
    except ValueError:  # every text is shorter than one shingle
        return pd.DataFrame(columns=["a", "b", "jaccard", "containment"])
    frequency = np.asarray(matrix.sum(axis=0)).ravel()
    keep = (frequency >= 2) & (frequency <= max(max_df * len(texts), 20))
    sizes = np.asarray(matrix[:, frequency <= max(max_df * len(texts), 20)].sum(axis=1)).ravel()
    matrix = matrix[:, keep].tocsr()
    frames = []
    for start in range(0, matrix.shape[0], block):
        overlap = (matrix[start:start + block] @ matrix.T).tocoo()
        a, b, shared = overlap.row + start, overlap.col, overlap.data
        mask = (a < b) & (shared >= 3)
        a, b, shared = a[mask], b[mask], shared[mask]
        jaccard = shared / (sizes[a] + sizes[b] - shared)
        containment = shared / np.minimum(sizes[a], sizes[b])
        mask = (jaccard >= NEAR_DUPLICATE_JACCARD) | (containment >= TEMPLATE_CONTAINMENT)
        frames.append(pd.DataFrame({"a": a[mask], "b": b[mask], "jaccard": jaccard[mask],
                                    "containment": containment[mask]}))
    return pd.concat(frames, ignore_index=True)


def semantic_pairs(vectors: np.ndarray, threshold: float = SEMANTIC_COSINE, block: int = 2000) -> pd.DataFrame:
    """Paraphrase pairs that share meaning but little wording."""
    frames = []
    for start in range(0, len(vectors), block):
        scores = vectors[start:start + block] @ vectors.T
        a, b = np.nonzero(scores >= threshold)
        values = scores[a, b]
        a = a + start
        mask = a < b
        frames.append(pd.DataFrame({"a": a[mask], "b": b[mask], "cosine": values[mask]}))
    return pd.concat(frames, ignore_index=True)


def cluster(n: int, *pairs: pd.DataFrame) -> np.ndarray:
    a = np.concatenate([p["a"].to_numpy(dtype=int) for p in pairs])
    b = np.concatenate([p["b"].to_numpy(dtype=int) for p in pairs])
    graph = sparse.coo_matrix((np.ones(len(a)), (a, b)), shape=(n, n))
    return connected_components(graph, directed=False)[1]


def stable_id(subject: str, body: str) -> str:
    return "t_" + hashlib.sha256(f"{subject}\x1f{body}".encode()).hexdigest()[:20]


def embed(texts: list[str], cache: Path) -> np.ndarray | None:
    """Pretrained embeddings, used for grouping only. None when the model is unavailable."""
    key = hashlib.sha256("\x1e".join(texts).encode()).hexdigest()
    if cache.exists():
        stored = np.load(cache)
        if str(stored["key"]) == key:
            return stored["vectors"]
    from app.config import get_settings
    from app.services.embedding_service import EmbeddingService

    service = EmbeddingService(get_settings().embedding_model)
    if not service.load():
        return None
    vectors = service.encode(texts)
    np.savez(cache, key=key, vectors=vectors)
    return vectors


def prepare(raw: pd.DataFrame, use_semantic: bool, cache: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    required = {"subject", "body", "queue", "priority"}
    if missing := required - set(raw.columns):
        raise SystemExit(f"Dataset is missing required columns: {sorted(missing)}")
    report: dict = {"rows_raw": len(raw)}
    frame = raw
    if "language" in frame:
        frame = frame[frame["language"].str.strip().str.lower() == "en"]
    report["rows_english"] = len(frame)
    frame = frame.assign(
        queue=frame["queue"].str.strip(), priority=frame["priority"].str.strip().str.lower(),
        text=[build_model_text(s, b) for s, b in zip(frame["subject"], frame["body"])],
        text_hash=[content_hash(s, b) for s, b in zip(frame["subject"], frame["body"])],
    )
    usable = (frame["text"].str.len() >= 10) & (frame["queue"] != "") & (frame["priority"] != "")
    report["rows_dropped_empty"] = int((~usable).sum())
    frame = frame[usable]

    # Exact duplicates: identical labels keep one copy, conflicting labels are quarantined.
    label_variants = frame.groupby("text_hash")[["queue", "priority"]].nunique().max(axis=1)
    conflicting = set(label_variants[label_variants > 1].index)
    quarantine = frame[frame["text_hash"].isin(conflicting)]
    report["conflicting_label_records_quarantined"] = len(quarantine)
    frame = frame[~frame["text_hash"].isin(conflicting)]
    before = len(frame)
    frame = frame.drop_duplicates("text_hash").reset_index(drop=True)
    report["exact_duplicates_removed"] = before - len(frame)
    frame["record_id"] = [stable_id(s, b) for s, b in zip(frame["subject"], frame["body"])]

    texts = [normalize_for_duplicates(s, b) for s, b in zip(frame["subject"], frame["body"])]
    lexical = similar_pairs(texts)
    near = lexical[lexical["jaccard"] >= NEAR_DUPLICATE_JACCARD]
    template = lexical[lexical["containment"] >= TEMPLATE_CONTAINMENT]
    pairs = [near, template]
    vectors = embed(texts, cache) if use_semantic else None
    if vectors is not None:
        paraphrases = semantic_pairs(vectors)
        pairs.append(paraphrases)
        report["semantic_paraphrase_pairs"] = len(paraphrases)
    report["semantic_grouping_applied"] = vectors is not None

    n = len(frame)
    frame["duplicate_cluster"] = cluster(n, near)
    frame["template_group"] = cluster(n, template)
    frame["group_id"] = cluster(n, *pairs)
    sizes = frame["group_id"].value_counts()
    linked = pd.concat([p[["a", "b"]] for p in pairs]).drop_duplicates()
    queue, priority = frame["queue"].to_numpy(), frame["priority"].to_numpy()
    disagree_queue = queue[linked["a"]] != queue[linked["b"]]
    disagree_priority = priority[linked["a"]] != priority[linked["b"]]
    flagged = np.unique(linked[disagree_queue | disagree_priority].to_numpy())
    report |= {
        "rows_final": n,
        "near_duplicate_pairs": len(near),
        "template_pairs": len(template),
        "groups": int(sizes.size),
        "groups_with_multiple_records": int((sizes > 1).sum()),
        "records_in_multi_record_groups": int(sizes[sizes > 1].sum()),
        "largest_groups": sizes.head(10).tolist(),
        "related_pairs": len(linked),
        "related_pairs_with_different_queue": int(disagree_queue.sum()),
        "related_pairs_with_different_priority": int(disagree_priority.sum()),
        "records_flagged_for_label_review": len(flagged),
        "parameters": {
            "shingle_size": SHINGLE_SIZE, "near_duplicate_jaccard": NEAR_DUPLICATE_JACCARD,
            "template_containment": TEMPLATE_CONTAINMENT, "semantic_cosine": SEMANTIC_COSINE,
            "max_shingle_document_frequency": MAX_SHINGLE_DF,
        },
        "conversation_metadata": "The dataset has no conversation, customer or timestamp columns.",
    }
    features = frame[["record_id", "subject", "body"]]
    labels = frame[["record_id", "queue", "priority"]]
    groups = frame[["record_id", "text_hash", "duplicate_cluster", "template_group", "group_id"]].copy()
    groups["label_review_flag"] = groups.index.isin(flagged)
    return features, labels, groups, report


def run(dataset: str, source: Path | None = None, use_semantic: bool = True) -> dict:
    paths = workspace(dataset)
    source = source or (RAW_FILE if dataset == "real" else FIXTURE_FILE)
    paths["processed"].mkdir(parents=True, exist_ok=True)
    features, labels, groups, report = prepare(
        read_raw(source), use_semantic, paths["processed"] / "grouping_embeddings.npz"
    )
    features.to_csv(paths["processed"] / "features.csv", index=False)
    labels.to_csv(paths["processed"] / "labels.csv", index=False)
    groups.to_csv(paths["processed"] / "groups.csv", index=False)
    report["source"] = source.name
    write_json(paths["reports"] / "preprocessing_report.json", report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=["real", "fixture"], default="real")
    parser.add_argument("--input", type=Path, help="Local CSV with the same columns")
    parser.add_argument("--no-semantic", action="store_true", help="Skip embedding-based paraphrase grouping")
    args = parser.parse_args()
    for key, value in run(args.dataset, args.input, not args.no_semantic).items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
