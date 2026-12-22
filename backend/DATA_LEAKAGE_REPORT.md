# Data leakage report

Machine-readable version: [artifacts/metrics/leakage_report.json](artifacts/metrics/leakage_report.json).
**Audit status: PASS.** A pass means that the checks below passed. It does not prove that no leakage exists.

## What was found in the data

| | |
|---|---|
| Raw rows / English rows | 28,587 / 16,338 |
| Exact duplicates removed | 1 |
| Conflicting labels on identical text | 0 |
| Near-duplicate pairs / template pairs | 6,347 / 3,976 |
| Paraphrase pairs (embedding) | 23,930 |
| Records related to at least one other record | 13,068 of 16,337 |
| Independent groups | 7,016 |
| Records in related pairs whose labels disagree | 3,052 (flagged, kept) |

The dataset has almost no exact duplicates but is full of reworded copies. The effect was measured on validation data: accuracy was about 47% when only
wording overlap was isolated and about 37% once paraphrases were isolated as well.

A random row split would have placed many of these related records on both sides.

## Controls

| Risk | Control |
|---|---|
| Labels or answers as input | Allowlist of `subject` and `body`; any other column raises an error; labels are stored in a separate file |
| Exact duplicates | Removed by normalized hash; copies with conflicting labels are quarantined |
| Near duplicates, templates | Word 3-gram Jaccard of at least 0.30 or containment of at least 0.60, ignoring phrases found in over 1% of records |
| Paraphrases | Pretrained embedding cosine of at least 0.90 |
| Related records across splits | Connected components form groups; `StratifiedGroupKFold` with seed 42; assertions on every key |
| Preprocessing | The vectorizer is fitted inside the pipeline on training text only |
| Tuning | Model and thresholds chosen on validation data; training code never loads the test split |
| Repeated use of the test split | Every evaluation is recorded in `artifacts/metrics/test_set_usage.json` |
| Time | Similarity, matching and context accept only messages and events up to time T; the email itself is excluded |
| Human corrections | Stored separately; no prediction code reads them |
| Scenario data | Separate inputs and labels; never used for training; a fresh holdout was written and hashed before the final changes |

## Split

| Split | Records | Groups | SHA-256 of record IDs |
|---|---|---|---|
| train | 13,015 (79.7%) | 5,450 | `5ac62513aa83447c` |
| validation | 1,545 (9.5%) | 784 | `13305e24de3b355e` |
| test | 1,777 (10.9%) | 782 | `aebfe2be08a708b5` |

Three groups larger than 1% of the data (1281, 508, 393 records) are kept in training, because one of them would dominate a held-out split.
This is evaluation round 2: its test fold was never scored before, and the round 1 test fold is now training data.

## Verified checks

| Check | Result |
|---|---|
| feature allowlist | PASS |
| forbidden features rejected | PASS |
| labels stored separately | PASS |
| every record in exactly one split | PASS |
| exact text overlap | PASS |
| duplicate cluster overlap | PASS |
| template overlap | PASS |
| combined group overlap | PASS |
| recomputed model text overlap | PASS |
| recomputed near duplicate overlap | PASS |
| classifier vocabulary isolation | PASS |
| classifier idf matches training only fit | PASS |
| priority vocabulary isolation | PASS |
| priority idf matches training only fit | PASS |

The temporal rules are verified by `tests/leakage/test_temporal.py`; planted leaks are detected by `tests/leakage/test_training_leakage.py`.

## Not verifiable

- **conversation overlap public dataset**: Dataset has no conversation or customer identifiers; near-duplicate, template and paraphrase groups are the only available proxy.
- **chronological split public dataset**: Dataset has no timestamps.
- **undetected paraphrases**: Loose LLM paraphrases below the similarity thresholds cannot be identified because the dataset does not publish generation lineage.

## Residual risk

- Paraphrases below the thresholds can still cross splits, which would make test scores optimistic. The dataset publishes no record of which
  tickets were generated from the same source.
- Grouping looks at all records before the split. It decides only which records stay together; nothing from it is a model input.
- Rules and scenarios have the same author. The final holdout was not used for tuning, but it is not independent evidence.
