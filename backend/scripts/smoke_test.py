"""End-to-end check against a running server: `python -m scripts.smoke_test --url http://127.0.0.1:8000`.

Signs in as the administrator given with --email; the password is asked for, or read from PRIORIX_SMOKE_PASSWORD.
Uses unique message IDs. It adds a few fictional emails and one disabled category to the server's database.
"""
from __future__ import annotations

import argparse
import getpass
import os
import sys
import uuid

import httpx


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--email", required=True)
    args = parser.parse_args()
    client = httpx.Client(base_url=args.url, timeout=60)
    password = os.environ.get("PRIORIX_SMOKE_PASSWORD") or getpass.getpass(f"Password for {args.email}: ")
    if (login := client.post("/api/v1/auth/login", json={"email": args.email, "password": password})).status_code != 200:
        raise SystemExit(login.json()["error"]["message"])
    run, results = uuid.uuid4().hex[:8], []

    def check(name: str, passed: bool, detail="") -> None:
        results.append(passed)
        print(f"{'PASS' if passed else 'FAIL'}  {name}  {detail}")

    def analyze(body: str, subject: str, at: str = "2026-12-14T10:00:00+05:30", who: str = "a", **extra) -> dict:
        payload = {"sender": f"{who}.{run}@example.com", "recipients": ["support@example.com"], "subject": subject, "body": body, "received_at": at, **extra}
        response = client.post("/api/v1/emails/analyze", json=payload)
        response.raise_for_status()
        return response.json()

    ready = client.get("/ready").json()
    check("ready", ready["status"] == "ready", {k: v["ready"] for k, v in ready["components"].items()})
    first = analyze("Please refund my payment of ₹24,500, reset my password and send the updated invoice before 5 PM tomorrow.", "Three requests", message_id=f"<{run}-1@example.com>")
    check("multi-intent tasks", len(first["workflows"]) == 3, [w["action_type"] for w in first["workflows"]])
    check("entities", bool(first["entities"]["deadlines"] and first["entities"]["monetary_amounts"]))
    outage = analyze("Our production server has stopped responding.", "Server", who="b")
    check("hidden critical", outage["prediction"]["priority"]["level"] == "CRITICAL", outage["prediction"]["priority"]["score"])
    promo = analyze("Limited time offer, buy now!", "URGENT!!! 70% discount on premium plans", who="c")
    check("fake urgency", promo["prediction"]["priority"]["level"] == "LOW", promo["prediction"]["priority"]["score"])
    follow = analyze("Any update?", "Re: Three requests", "2026-12-16T10:00:00+05:30", in_reply_to=f"<{run}-1@example.com>")
    check("conversation", follow["conversation"]["id"] == first["conversation"]["id"], follow["conversation"]["match_type"])
    base = f"/api/v1/emails/{outage['id']}"
    check("explain", bool(client.get(f"{base}/explain").json()["rules_applied"]))
    what_if = client.post(f"{base}/counterfactual", json={"disabled_factors": ["business_impact"]}).json()
    check("counterfactual", what_if["score_change"] < 0, what_if["score_change"])
    check("similar", client.get(f"{base}/similar").status_code == 200)
    category = client.post("/api/v1/categories", json={"name": f"Smoke {run}", "description": "Temporary smoke test category", "default_department": "Testing", "default_action": "None"})
    check("category create and disable", category.status_code == 201 and client.patch(f"/api/v1/categories/{category.json()['id']}", json={"is_active": False}).json()["is_active"] is False)
    check("workflow update", client.patch(f"/api/v1/workflows/{first['workflows'][0]['id']}", json={"state": "ASSIGNED", "actor": "smoke"}).json()["state"] == "ASSIGNED")
    client.post("/api/v1/feedback", json={"email_id": outage["id"], "corrected_priority": "HIGH", "reviewer": "smoke"}).raise_for_status()
    review = client.get(base).json()
    check("feedback keeps prediction", review["prediction"]["priority"]["level"] == "CRITICAL" and review["effective"]["priority"]["value"] == "HIGH")
    if client.get("/api/v1/simulation/status").json()["active"]:
        print("SKIP  simulation (one is already active on this server)")
    else:
        advanced = client.post("/api/v1/simulation/advance", json={"hours": 24, "start_at": "2026-12-14T10:00:00+05:30"}).json()
        check("simulation", advanced["changed"] > 0, f"{advanced['changed']} of {advanced['open_cases_recalculated']} cases changed")
        check("simulation reset", client.post("/api/v1/simulation/reset").json()["active"] is False)
    for path in ("/api/v1/emails", "/api/v1/conversations", "/api/v1/dashboard", "/api/v1/analytics", "/api/v1/analytics/confusion-matrix", "/api/v1/analytics/misclassifications", "/openapi.json"):
        check(f"GET {path}", client.get(path).status_code == 200)
    print(f"{sum(results)}/{len(results)} checks passed")
    sys.exit(not all(results))


if __name__ == "__main__":
    main()
