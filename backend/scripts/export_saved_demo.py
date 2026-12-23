"""Save the engine's real answers for the 300 fictional demo emails, for a demo website without a server.

`python -m scripts.export_saved_demo` writes `../frontend/demo-data`. It uses a new temporary database that holds
only `data/demo/emails.csv`; `priorix.db`, `.env` and connected mailboxes are never read.
"""
from __future__ import annotations

import itertools
import json
import random
import shutil
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.deps import SESSION_COOKIE
from app.config import BACKEND_ROOT, Settings
from app.container import Container
from app.core.clock import Clock
from app.main import create_app
from app.models import DEMO_EMAIL
from app.services import accounts
from app.services.csv_io import parse_upload

OUT = BACKEND_ROOT.parent / "frontend" / "demo-data"
NOW = datetime(2026, 12, 16, 3, 30, tzinfo=timezone.utc)  # the demo's fixed "today"; src/demo/config.ts has the same value
DAYS, STEPS = 14, (1, 3)  # simulated days that are saved, and the step sizes offered
API = "/api/v1"
EXAMPLES = json.loads((BACKEND_ROOT.parent / "frontend" / "src" / "features" / "analyze" / "examples.json").read_text(encoding="utf-8"))


def write(name: str, value) -> None:
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    with tempfile.TemporaryDirectory() as folder:
        settings = Settings(_env_file=None, database_url=f"sqlite:///{folder}/demo.db", token_key_file=Path(folder) / "key", demo_only=True, local_only=False, log_level="ERROR")
        container = Container(settings, clock=Clock(lambda: NOW))
        with TestClient(create_app(settings, container)) as client:
            with container.session_factory() as session:
                demo = accounts.create_user(session, DEMO_EMAIL, None, NOW)
                token = accounts.sign_in(session, demo, NOW, timedelta(days=1))
                session.commit()
            sources, _, _ = parse_upload((settings.data_dir / "demo" / "emails.csv").read_bytes(), settings)
            with container.session_for(demo.id) as session:
                created, _, failed = container.pipeline.ingest(session, sources)
            assert len(created) == 300 and not failed
            client.cookies.set(SESSION_COOKIE, token)
            export(client)


def export(client: TestClient) -> None:
    def get(path: str, **params):
        response = client.get(path if path.startswith("/ready") else API + path, params=params)
        response.raise_for_status()
        return response.json()

    def post(path: str, body: dict | None = None):
        response = client.post(API + path, json=body)
        response.raise_for_status()
        return response.json()

    def every(path: str, **params) -> list[dict]:
        first = get(path, page_size=100, **params)
        return first["items"] + [i for page in range(2, first["pages"] + 1) for i in get(path, page_size=100, page=page, **params)["items"]]

    def at_this_time() -> dict:
        """Everything that depends on the current or simulated time."""
        ids = lambda **p: sorted(e["id"] for e in every("/emails", **p))  # noqa: E731
        return {"dashboard": get("/dashboard"), "unresolved": ids(unresolved=True), "overdue": ids(deadline_status="overdue"), "approaching": ids(deadline_status="approaching"),
                "conversations": every("/conversations")}

    emails = every("/emails", sort="id", order="asc")
    reviews = {e["id"]: get(f"/emails/{e['id']}") for e in emails}
    write("core.json", {
        "now": NOW.isoformat().replace("+00:00", "Z"), "emails": [{**e, "text": reviews[e["id"]]["email"]["body"]} for e in emails], "workflows": every("/workflows"),
        "categories": get("/categories"), "rules": get("/workflow-rules"), "ready": get("/ready"), "security": {**get("/auth/security"), "sessions": []}, "gmail": get("/gmail"),
        "csv": client.get(f"{API}/emails/export.csv").text, **at_this_time()})
    write("analytics.json", {"report": get("/analytics"), **{k: {t: get(f"/analytics/{k}", task=t, **p) for t in ("category", "priority")} for k, p in (("confusion-matrix", {}), ("misclassifications", {"limit": 10}))}})
    write("conversations.json", {c["id"]: get(f"/conversations/{c['id']}") for c in every("/conversations")})

    for email_id, review in reviews.items():
        scoring = sorted(k for k, f in review["prediction"]["priority"]["factors"].items() if f["points"])
        what_if, original = {}, None
        for size in range(1, len(scoring) + 1):
            for off in itertools.combinations(scoring, size):
                answer = post(f"/emails/{email_id}/counterfactual", {"disabled_factors": list(off)})
                original = answer.pop("original")
                what_if["+".join(off)] = answer
        write(f"emails/{email_id}.json", {"review": review, "similar": get(f"/emails/{email_id}/similar", limit=5), "original": original, "what_if": what_if})

    saved = []
    for example in EXAMPLES:
        body = {"sender": example["sender"], "recipients": [example["recipients"]], "subject": example["subject"], "body": example["body"], "received_at": NOW.isoformat(), "persist": False}
        saved.append({"subject": example["subject"], "body": example["body"], "answer": post("/emails/analyze", body)})
    write("examples.json", saved)

    checks = parity_checks(emails, get)

    start = max(datetime.fromisoformat(e["received_at"]) for e in emails) - timedelta(days=21)
    for day in range(DAYS + 1):
        for step in STEPS:
            if day + step <= DAYS:
                post("/simulation/reset")
                if day:
                    post("/simulation/advance", {"hours": day * 24, "start_at": start.isoformat()})
                    answer = post("/simulation/advance", {"hours": step * 24})
                else:
                    answer = post("/simulation/advance", {"hours": step * 24, "start_at": start.isoformat()})
                write(f"simulation/{day}-{day + step}.json", answer)
                if step == 1:
                    write(f"simulation/day-{day + 1}.json", at_this_time())
    post("/simulation/reset")
    # The website's own filtering is tested against these answers of the real backend.
    target = OUT.parent / "src" / "tests" / "fixtures" / "demo-parity.json"
    target.write_text(json.dumps(checks, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    size = sum(p.stat().st_size for p in OUT.rglob("*.json"))
    print(f"{len(reviews)} emails, {sum(1 for _ in OUT.rglob('*.json'))} files, {size / 1e6:.1f} MB, {len(checks)} parity checks")


def parity_checks(emails: list[dict], get) -> list[dict]:
    pick = random.Random(7)
    categories, departments = sorted({e["category"] for e in emails if e["category"]}), sorted({e["department"] for e in emails if e["department"]})
    words = ["refund", "SERVER", "GST", "%", "_", "₹", "example.com", "any update", "zzz"]
    moments = [e["received_at"] for e in emails]
    choices = {"search": words, "category": categories, "priority": ["LOW", "MEDIUM", "HIGH", "CRITICAL"], "department": departments, "needs_review": [True, False], "unresolved": [True, False],
               "deadline_status": ["overdue", "approaching"], "received_from": moments, "received_to": moments}
    queries = [("/emails", {"sort": s, "order": o, "page": p, "page_size": 20}) for s in ("received_at", "priority", "sender") for o in ("asc", "desc") for p in (1, 7)]
    queries += [("/emails", {k: v, "page_size": 20}) for k, values in choices.items() for v in pick.sample(values, min(4, len(values)))]
    queries += [("/emails", {**{k: pick.choice(choices[k]) for k in pick.sample(list(choices), 2)}, "sort": pick.choice(["received_at", "priority", "sender"]), "order": pick.choice(["asc", "desc"]), "page_size": 20}) for _ in range(40)]
    queries += [("/conversations", {**({"status": s} if s else {}), "min_messages": m, "page": p, "page_size": 15}) for s in (None, "OPEN", "RESOLVED", "REOPENED") for m in (1, 2) for p in (1, 2)]
    options = {"state": ["CLASSIFIED", "RESOLVED"], "department": departments, "priority": choices["priority"], "search": words, "deadline_status": choices["deadline_status"], "email_id": [e["id"] for e in emails]}
    queries += [("/workflows", {k: v, "page_size": 20}) for k, values in options.items() for v in pick.sample(values, min(4, len(values)))]
    queries += [("/workflows", {**{k: pick.choice(options[k]) for k in pick.sample(list(options), 2)}, "page_size": 20}) for _ in range(20)]
    checks = []
    for path, query in queries:
        answer = get(path, **query)
        checks.append({"path": API + path, "query": query, "total": answer["total"], "pages": answer["pages"], "ids": [i["id"] for i in answer["items"]]})
    return checks


if __name__ == "__main__":
    main()
