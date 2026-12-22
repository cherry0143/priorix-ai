import shutil

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.main import create_app
from app.models import Email, ExtractedEntity, Prediction, Workflow
from app.services.embedding_service import EmbeddingService
from tests.conftest import cookie_for

EMAIL = {"sender": "Asha Rao <Asha.Rao@example.com>", "recipients": ["support@example.com"], "subject": "Refund for ORD-10101",
         "body": "Please refund my payment of ₹24,500 before 5 PM tomorrow.\n\nRegards,\nAsha Rao", "received_at": "2026-12-14T10:00:00+05:30", "message_id": "<m1@example.com>"}
HEADER = "sender,subject,body,received_at,recipients\n"
ROWS = "".join(f"user{i}@example.com,Topic {i},Please check the {w} for me,2026-12-{14 + i % 5}T10:0{i}:00+05:30,support@example.com\n"
               for i, w in enumerate(["invoice payment", "software crash", "salary leave", "parcel exchange", "server outage report"]))


def analyze(client, **changes):
    return client.post("/api/v1/emails/analyze", json={**EMAIL, **changes})


def upload(client, content, **params):
    return client.post("/api/v1/emails/upload", files={"file": ("emails.csv", content)}, params=params)


def error(response, status, code):
    assert response.status_code == status, response.text
    body = response.json()["error"]
    assert body["code"] == code and set(body) == {"code", "message", "details"}
    return body


# ---------------------------------------------------------------- health
def test_health_and_ready(client):
    assert client.get("/health").json()["status"] == "running"
    report = client.get("/ready").json()
    assert report["status"] == "ready"
    assert set(report["components"]) == {"database", "classification_model", "priority_model", "nlp_model", "embedding_model"}
    assert report["components"]["classification_model"]["trained_on_real_dataset"] is False


def test_openapi_lists_every_required_endpoint(client):
    paths = client.get("/openapi.json").json()["paths"]
    required = """GET /health|GET /ready|POST /api/v1/emails/upload|POST /api/v1/emails/analyze|GET /api/v1/emails|GET /api/v1/emails/{email_id}
        |GET /api/v1/emails/{email_id}/similar|GET /api/v1/emails/{email_id}/explain|POST /api/v1/emails/{email_id}/counterfactual|GET /api/v1/conversations
        |GET /api/v1/conversations/{conversation_id}|GET /api/v1/categories|POST /api/v1/categories|PATCH /api/v1/categories/{category_id}|GET /api/v1/workflows
        |PATCH /api/v1/workflows/{workflow_id}|POST /api/v1/feedback|GET /api/v1/feedback/{email_id}|GET /api/v1/dashboard|GET /api/v1/analytics
        |GET /api/v1/analytics/confusion-matrix|GET /api/v1/analytics/misclassifications|POST /api/v1/simulation/advance|POST /api/v1/simulation/reset|GET /api/v1/simulation/status"""
    for item in required.split("|"):
        method, path = item.split()
        assert method.lower() in paths[path], item


# ---------------------------------------------------------------- analysis
def test_analyze_returns_the_complete_review(client):
    response = analyze(client)
    assert response.status_code == 201
    body = response.json()
    assert body["stored"] and body["email"]["sender"] == "asha.rao@example.com" and body["processing_ms"] > 0
    assert body["entities"]["monetary_amounts"][0]["normalized_value"] == "INR 24500.00"
    assert body["entities"]["deadlines"][0]["normalized_value"] == "2026-12-15T11:30:00+00:00"
    assert body["entities"]["reference_numbers"][0]["normalized_value"] == "ORD-10101"
    assert "Asha Rao" in [n["normalized_value"] for n in body["entities"]["names"]]
    assert [w["action_type"] for w in body["workflows"]] == ["refund_payment"]
    priority = body["prediction"]["priority"]
    assert set(priority["factors"]) == {"ml_urgency", "business_impact", "deadline", "follow_ups", "unresolved_duration", "escalation"}
    assert priority["raw_score"] == pytest.approx(sum(f["points"] for f in priority["factors"].values()), abs=0.01)
    assert client.get(f"/api/v1/emails/{body['id']}").json()["prediction"] == body["prediction"]


def test_analyze_is_idempotent(client):
    first, second = analyze(client), analyze(client)
    assert second.status_code == 200 and second.json()["already_existed"] and second.json()["id"] == first.json()["id"]
    assert client.get("/api/v1/workflows").json()["total"] == 1


def test_analyze_without_persisting_stores_nothing(client, session):
    body = analyze(client, persist=False).json()
    assert not body["stored"] and body["id"] is None and body["prediction"]["category"]
    for table in (Email, Prediction, ExtractedEntity, Workflow):
        assert session.scalar(select(func.count()).select_from(table)) == 0
    assert analyze(client).status_code == 201


@pytest.mark.parametrize("changes", [{"sender": "nobody"}, {"subject": " ", "body": " "}, {"received_at": "yesterday"}, {"received_at": "2026-12-14T10:00:00"}, {"unknown": 1}])
def test_analyze_rejects_invalid_input(client, changes):
    error(analyze(client, **changes), 422, "validation_error")


def test_validation_errors_do_not_echo_the_email(client):
    assert "SECRET-BODY" not in analyze(client, body="SECRET-BODY", sender="bad").text


def test_missing_field_is_named(client):
    response = client.post("/api/v1/emails/analyze", json={"subject": "x"})
    assert {"body.sender", "body.received_at"} <= {d["field"] for d in error(response, 422, "validation_error")["details"]}


def test_too_long_body(client, settings):
    error(analyze(client, body="x" * (settings.max_body_chars + 1)), 422, "invalid_input")


def test_html_and_emoji_only_emails_are_accepted(client):
    assert analyze(client, body="<div>Please <b>refund</b> ₹500</div>").json()["email"]["body"] == "Please refund ₹500"
    review = analyze(client, subject="", body="👍", message_id="<2@example.com>").json()
    assert review["prediction"]["priority"]["level"] == "LOW"


# ---------------------------------------------------------------- listing
def test_pagination_filters_sorting_and_search(client):
    upload(client, HEADER + ROWS).raise_for_status()
    page = client.get("/api/v1/emails", params={"page": 2, "page_size": 2, "sort": "id", "order": "asc"}).json()
    assert (page["total"], page["pages"], len(page["items"])) == (5, 3, 2)
    scores = [i["priority_score"] for i in client.get("/api/v1/emails", params={"sort": "priority"}).json()["items"]]
    assert scores == sorted(scores, reverse=True)
    assert client.get("/api/v1/emails", params={"search": "PARCEL"}).json()["total"] == 1
    assert client.get("/api/v1/emails", params={"search": "%"}).json()["total"] == 0
    for item in client.get("/api/v1/emails").json()["items"]:
        for name, key in (("category", "category"), ("priority", "priority_level"), ("department", "department")):
            ids = {i["id"] for i in client.get("/api/v1/emails", params={name: item[key], "page_size": 100}).json()["items"]}
            assert item["id"] in ids
    assert client.get("/api/v1/emails", params={"received_from": "2026-12-16T00:00:00+05:30"}).json()["total"] == 3
    for bad in ({"page": 0}, {"page_size": 101}, {"sort": "password"}, {"priority": "SEVERE"}):
        error(client.get("/api/v1/emails", params=bad), 422, "validation_error")


@pytest.mark.parametrize("method,path", [("get", "/emails/999"), ("get", "/emails/999/similar"), ("get", "/emails/999/explain"), ("get", "/conversations/999"),
                                         ("get", "/feedback/999"), ("get", "/emails/upload/none"), ("get", "/nothing")])
def test_unknown_ids(client, method, path):
    error(getattr(client, method)(f"/api/v1{path}"), 404, "not_found")


def test_export_neutralises_formulas(client):
    analyze(client, subject="=HYPERLINK(\"http://x\")")
    text = client.get("/api/v1/emails/export.csv").text
    assert "'=HYPERLINK" in text and "refund my payment" not in text


# ---------------------------------------------------------------- upload
def test_upload_twice_creates_no_duplicates(client):
    first = upload(client, HEADER + ROWS)
    assert first.status_code == 201 and first.json()["created"] == 5 and first.json()["status"] == "COMPLETED"
    tasks = client.get("/api/v1/workflows").json()["total"]
    second = upload(client, HEADER + ROWS).json()
    assert (second["created"], second["skipped_existing"]) == (0, 5)
    assert client.get("/api/v1/workflows").json()["total"] == tasks
    assert client.get("/api/v1/emails").json()["total"] == 5


def test_background_upload_reports_progress(client):
    job = upload(client, HEADER + ROWS, background=True)
    assert job.status_code == 202
    done = client.get(f"/api/v1/emails/upload/{job.json()['id']}").json()
    assert (done["status"], done["processed"], done["created"]) == ("COMPLETED", 5, 5)


def test_bad_rows_are_reported_and_good_rows_kept(client):
    bad = "not-an-address,S,B,2026-12-14T10:00:00+05:30,\nx@example.com,S,B,not a date,\nx@example.com,S\n"
    result = upload(client, HEADER + bad + ROWS).json()
    assert (result["total"], result["created"], result["failed"]) == (8, 5, 3)
    assert [e["row"] for e in result["errors"]] == [2, 3, 4]


@pytest.mark.parametrize("content", [b"", b"   ", b"subject,body\nx,y\n", HEADER.encode(), b"\xff\xfe\x00\x01", b"sender,subject,body,received_at\n\x00,a,b,c\n",
                                     b"sender,sender,subject,body,received_at\na,b,c,d,e\n"])
def test_invalid_files_are_rejected(client, content):
    error(upload(client, content), 422, "invalid_input")


def test_upload_limits(settings, make_container):
    small = settings.model_copy(update={"max_upload_rows": 2, "max_request_bytes": 3000})
    container = make_container(small)
    with TestClient(create_app(small, container)) as client:
        client.cookies.update(cookie_for(container))
        error(upload(client, HEADER + ROWS), 413, "payload_too_large")
        error(upload(client, HEADER + "x" * 5000), 413, "payload_too_large")


def test_failure_in_one_record_rolls_it_back_completely(client, container, session, monkeypatch):
    original = container.pipeline._store_priority

    def failing(db, email, *rest):
        if email.subject == "Topic 2":
            raise RuntimeError("simulated failure")
        return original(db, email, *rest)

    monkeypatch.setattr(container.pipeline, "_store_priority", failing)
    result = upload(client, HEADER + ROWS).json()
    assert (result["created"], result["failed"]) == (4, 1) and result["errors"][0]["type"] == "RuntimeError"
    assert session.scalar(select(func.count(Email.id)).where(Email.subject == "Topic 2")) == 0
    assert session.scalar(select(func.count(Prediction.id))) == 4


# ---------------------------------------------------------------- explanation
def test_explanation_uses_real_evidence(client, container):
    email = analyze(client, subject="Invoice", body="The invoice payment and bank transaction show a wrong tax balance. Please refund the charge.").json()
    body = client.get(f"/api/v1/emails/{email['id']}/explain").json()
    terms = body["model_evidence"]["category_terms"]
    vocabulary = container.registry.get("classifier").pipeline.named_steps["tfidf"].vocabulary_
    assert terms and all(t["term"] in vocabulary and t["contribution"] > 0 for t in terms)
    assert {"invoice", "refund"} & {t["original_phrase"].lower() for t in terms if t["original_phrase"]}
    assert {"rule_evidence", "conversation_evidence", "department"} <= set(body)


def test_counterfactual_changes_nothing_stored(client):
    email = analyze(client, body="Our production server has stopped responding.").json()
    url = f"/api/v1/emails/{email['id']}"
    result = client.post(f"{url}/counterfactual", json={"disabled_factors": ["business_impact"]}).json()
    assert result["original"]["level"] == "CRITICAL" and result["counterfactual"]["level"] != "CRITICAL"
    assert result["score_change"] < 0 and "severe_operational_risk" in result["skipped_rules"]
    assert client.get(url).json()["prediction"] == email["prediction"]
    error(client.post(f"{url}/counterfactual", json={"disabled_factors": ["luck"]}), 422, "validation_error")
    error(client.post(f"{url}/counterfactual", json={"disabled_factors": []}), 422, "validation_error")


def test_conversations(client):
    first = analyze(client).json()
    analyze(client, subject="Re: Refund for ORD-10101", body="Any update?", received_at="2026-12-16T10:00:00+05:30", message_id="<m2@example.com>", in_reply_to="<m1@example.com>")
    listing = client.get("/api/v1/conversations", params={"min_messages": 2, "status": "OPEN"}).json()
    assert listing["total"] == 1 and listing["items"][0]["customer_follow_ups"] == 1
    detail = client.get(f"/api/v1/conversations/{first['conversation']['id']}").json()
    assert [m["match_type"] for m in detail["messages"]] == ["UNRELATED", "CONFIRMED"] and detail["related_reference_ids"] == ["ORD-10101"]


# ---------------------------------------------------------------- configuration
def test_category_lifecycle_without_restart(client):
    new = {"name": "Travel Desk", "description": "flight hotel cab booking for employees", "example_phrases": ["please book a flight and hotel for the client visit"],
           "default_department": "Administration", "default_action": "Assign to travel coordinator", "sla_hours": 24}
    created = client.post("/api/v1/categories", json=new)
    assert created.status_code == 201
    error(client.post("/api/v1/categories", json={**new, "name": "travel desk"}), 409, "conflict")
    text = dict(subject="Trip", body="please book a flight and hotel for the client visit")
    first = analyze(client, **text, message_id="<t1@example.com>").json()["prediction"]
    assert (first["category"], first["category_engine"], first["department"]) == ("Travel Desk", "semantic_category", "Administration")
    url = f"/api/v1/categories/{created.json()['id']}"
    assert client.patch(url, json={"is_active": False}).json()["is_active"] is False
    second = analyze(client, **text, message_id="<t2@example.com>", sender="b@example.com").json()["prediction"]
    assert second["category"] != "Travel Desk"
    error(client.patch(url, json={}), 422, "invalid_input")
    error(client.patch(url, json={"sla_hours": -1}), 422, "validation_error")
    error(client.patch("/api/v1/categories/999", json={"sla_hours": 5}), 404, "not_found")
    error(client.post("/api/v1/categories", json={**new, "name": "Empty", "description": "", "example_phrases": []}), 422, "invalid_input")


def test_disabled_trained_category_is_not_assigned(client):
    text = dict(subject="Invoice", body="invoice payment refund charge billing amount bank transaction")
    assert analyze(client, **text).json()["prediction"]["category"] == "Billing and Payments"
    billing = next(c for c in client.get("/api/v1/categories").json() if c["name"] == "Billing and Payments")
    client.patch(f"/api/v1/categories/{billing['id']}", json={"is_active": False})
    prediction = analyze(client, **text, message_id="<n@example.com>", sender="b@example.com").json()["prediction"]
    assert prediction["category"] != "Billing and Payments" and prediction["needs_review"]


def test_workflow_states_and_resolution(client):
    email = analyze(client).json()
    url = f"/api/v1/workflows/{email['workflows'][0]['id']}"
    error(client.patch(url, json={"state": "REOPENED"}), 409, "conflict")
    for state in ("ASSIGNED", "IN_PROGRESS", "RESOLVED"):
        response = client.patch(url, json={"state": state, "assignee": "ravi@example.com", "actor": "lead"})
        assert response.status_code == 200 and response.json()["state"] == state
    assert [e["to_state"] for e in response.json()["events"]] == ["RECEIVED", "CLASSIFIED", "ASSIGNED", "IN_PROGRESS", "RESOLVED"]
    review = client.get(f"/api/v1/emails/{email['id']}").json()
    assert review["current_priority"]["level"] == "LOW" and review["prediction"] == email["prediction"]
    assert client.get("/api/v1/conversations", params={"status": "RESOLVED"}).json()["total"] == 1
    assert client.patch(url, json={"state": "REOPENED"}).status_code == 200
    assert client.get("/api/v1/conversations", params={"status": "REOPENED"}).json()["total"] == 1
    error(client.patch(url, json={}), 422, "validation_error")
    error(client.patch("/api/v1/workflows/999", json={"assignee": "x"}), 404, "not_found")
    assert client.get("/api/v1/workflows", params={"state": "REOPENED", "department": "Finance"}).json()["total"] == 1


def test_routing_rule_change_applies_to_new_emails(client):
    rule = next(r for r in client.get("/api/v1/workflow-rules").json() if r["action_type"] == "refund_payment")
    client.patch(f"/api/v1/workflow-rules/{rule['id']}", json={"department": "Refund Desk"}).raise_for_status()
    assert analyze(client).json()["workflows"][0]["department"] == "Refund Desk"
    error(client.patch("/api/v1/workflow-rules/999", json={"department": "x"}), 404, "not_found")


# ---------------------------------------------------------------- feedback
def test_feedback_preserves_the_original_prediction(client):
    email = analyze(client).json()
    correction = {"email_id": email["id"], "corrected_category": "Human Resources", "corrected_priority": "CRITICAL", "comment": "VIP", "reviewer": "lead"}
    record = client.post("/api/v1/feedback", json=correction)
    assert record.status_code == 201 and record.json()["original"]["category"] == email["prediction"]["category"]
    review = client.get(f"/api/v1/emails/{email['id']}").json()
    assert review["prediction"] == email["prediction"]
    assert review["effective"]["priority"]["value"] == "CRITICAL" and review["effective"]["priority"]["source"] == "human_override"
    assert "VIP" in review["effective"]["category"]["override_reason"] and review["effective"]["department"]["source"] == "prediction"
    assert len(client.get(f"/api/v1/feedback/{email['id']}").json()) == 1
    assert client.get("/api/v1/emails").json()["items"][0]["human_corrected"]


@pytest.mark.parametrize("payload,status,code", [
    ({"email_id": 999, "corrected_priority": "LOW"}, 404, "not_found"), ({"email_id": 1}, 422, "validation_error"),
    ({"email_id": 1, "corrected_priority": "SEVERE"}, 422, "validation_error"), ({"email_id": 1, "corrected_category": "Nope"}, 422, "invalid_input"),
    ({"email_id": 1, "corrected_priority": "LOW", "is_prediction_correct": True}, 422, "validation_error"),
])
def test_invalid_feedback(client, payload, status, code):
    analyze(client)
    error(client.post("/api/v1/feedback", json=payload), status, code)


# ---------------------------------------------------------------- simulation
def test_simulation_changes_no_stored_data(client):
    email = analyze(client).json()
    url = f"/api/v1/emails/{email['id']}"
    assert client.get("/api/v1/simulation/status").json()["active"] is False
    result = client.post("/api/v1/simulation/advance", json={"hours": 40}).json()
    item = result["items"][0]
    assert item["after"]["score"] > item["before"]["score"]
    assert set(item["changed_factors"]) == {"deadline", "unresolved_duration"}
    assert client.get(url).json()["current_priority"] == email["current_priority"]
    assert client.get(url).json()["email"]["received_at"] == email["email"]["received_at"]
    error(client.post("/api/v1/simulation/recalculate"), 409, "conflict")
    assert client.post("/api/v1/simulation/advance", json={"hours": 2}).json()["advanced_hours"] == 42
    assert client.post("/api/v1/simulation/reset").json()["active"] is False
    status = client.get("/api/v1/simulation/status").json()
    assert status["advanced_hours"] == 0 and status["current_time"] == status["real_time"]
    error(client.post("/api/v1/simulation/advance", json={"hours": -1}), 422, "validation_error")


def test_simulation_does_not_rerun_models(client, container, monkeypatch):
    analyze(client)

    def fail(*_args, **_kwargs):
        raise AssertionError("models must not run during recalculation")

    monkeypatch.setattr(container.pipeline.embeddings, "encode", fail)
    monkeypatch.setattr(container.pipeline.classifier, "predict_probabilities", fail)
    monkeypatch.setattr(container.pipeline.extractor, "extract", fail)
    assert client.post("/api/v1/simulation/advance", json={"hours": 10}).status_code == 200


def test_real_recalculation_appends_history(client):
    email = analyze(client).json()
    assert client.post("/api/v1/simulation/recalculate").json()["changed"] == 1
    review = client.get(f"/api/v1/emails/{email['id']}").json()
    assert review["current_priority"]["score"] > email["current_priority"]["score"] and review["prediction"] == email["prediction"]


# ---------------------------------------------------------------- analytics and persistence
def test_dashboard_counts(client):
    upload(client, HEADER + ROWS)
    board = client.get("/api/v1/dashboard").json()
    assert board["total_emails"] == 5 == sum(c["count"] for c in board["by_priority"]) and board["conversations"] == 5


def test_analytics_return_measured_files(client, fixture_run):
    import json

    saved = json.loads((fixture_run / "artifacts" / "metrics" / "classification_report.json").read_text())
    assert client.get("/api/v1/analytics").json()["classification"] == saved
    matrix = client.get("/api/v1/analytics/confusion-matrix").json()
    assert sum(map(sum, matrix["matrix"])) == matrix["samples"] == saved["samples"]
    errors = client.get("/api/v1/analytics/misclassifications", params={"task": "priority", "limit": 1}).json()
    assert len(errors["most_frequent"]) <= 1


def test_data_survives_a_restart(client, container, settings, make_container):
    email = analyze(client).json()
    client.post("/api/v1/simulation/advance", json={"hours": 5})
    with TestClient(create_app(settings, make_container(settings, clock=container.clock)), cookies=client.cookies) as restarted:
        assert restarted.get(f"/api/v1/emails/{email['id']}").json()["prediction"] == email["prediction"]
        assert restarted.get("/api/v1/simulation/status").json()["advanced_hours"] == 5


# ---------------------------------------------------------------- degraded operation
class NoEmbeddings(EmbeddingService):
    def load(self):
        self.error = "OSError: embedding model could not be loaded"
        return False


def test_missing_models_are_declared_not_hidden(settings, make_container, tmp_path):
    empty = settings.model_copy(update={"artifacts_dir": tmp_path / "none"})
    container = make_container(empty, embeddings=NoEmbeddings("missing"))
    with TestClient(create_app(empty, container)) as client:
        client.cookies.update(cookie_for(container))
        report = client.get("/ready")
        assert report.status_code == 200 and report.json()["status"] == "degraded"
        assert not report.json()["components"]["classification_model"]["ready"] and not report.json()["components"]["embedding_model"]["ready"]
        prediction = analyze(client).json()["prediction"]
        assert prediction["category_engine"] == "keyword_baseline" and prediction["needs_review"]
        assert prediction["priority"]["source_priority_model"]["probabilities"] is None
        error(client.get("/api/v1/emails/1/similar"), 503, "service_unavailable")
        error(client.get("/api/v1/analytics"), 503, "service_unavailable")


def test_tampered_artifact_is_not_loaded(settings, make_container, tmp_path):
    shutil.copytree(settings.artifacts_dir, tmp_path / "a")
    with (tmp_path / "a" / "models" / "classifier.joblib").open("ab") as handle:
        handle.write(b"x")
    changed = settings.model_copy(update={"artifacts_dir": tmp_path / "a"})
    container = make_container(changed)
    container.start()
    assert "checksum" in container.registry.errors["classifier"] and container.registry.get("priority")


def test_unexpected_errors_hide_details(settings, container, monkeypatch):
    def explode(*_):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(container.pipeline, "analyze", explode)
    with TestClient(create_app(settings, container), raise_server_exceptions=False, cookies=cookie_for(container)) as client:
        response = analyze(client)
    error(response, 500, "internal_error")
    assert "secret" not in response.text and "Traceback" not in response.text


def test_cors_and_local_only(settings, make_container):
    local = settings.model_copy(update={"local_only": True})
    app = create_app(local, make_container(local))
    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 5000)) as client:
        assert client.get("/health", headers={"Origin": "http://localhost:5173"}).headers["access-control-allow-origin"] == "http://localhost:5173"
        assert "access-control-allow-origin" not in client.get("/health", headers={"Origin": "http://evil.example"}).headers
        assert client.get("/health", headers={"Host": "evil.example"}).status_code == 403
    with TestClient(app, base_url="http://localhost", client=("10.0.0.8", 5000)) as remote:
        error(remote.get("/health"), 403, "local_only")


# ---------------------------------------------------------------- deadlines, open cases and audit details
def seed_deadlines(client):
    """The test clock reads 20 December 2026, 06:00 UTC."""
    make = lambda n, body, **k: analyze(client, sender=f"s{n}@example.com", subject=f"Case {n}", body=body, message_id=f"<c{n}@example.com>", **k).json()["id"]  # noqa: E731
    return {
        "overdue": make(1, "Please send the signed form by tomorrow."),
        "approaching": make(2, "Please send the signed form by 21 December 2026."),
        "later": make(3, "Please send the signed form by 30 December 2026."),
        "promotion": make(4, "Flat 50% off! Limited time offer, ends 15 December 2026."),
        "resolved": make(5, "Please send the invoice by tomorrow."),
        "none": make(6, "Our production server has stopped responding."),
    }


def test_deadline_filters_and_dashboard_agree(client):
    ids = seed_deadlines(client)
    for task in client.get("/api/v1/workflows", params={"email_id": ids["resolved"]}).json()["items"]:
        client.patch(f"/api/v1/workflows/{task['id']}", json={"state": "RESOLVED"}).raise_for_status()
    listed = lambda **p: {i["id"] for i in client.get("/api/v1/emails", params=p).json()["items"]}  # noqa: E731
    assert listed(deadline_status="overdue") == {ids["overdue"]}
    assert listed(deadline_status="approaching") == {ids["approaching"]}
    assert listed(unresolved=False) == {ids["resolved"]} and ids["resolved"] not in listed(unresolved=True)
    board = client.get("/api/v1/dashboard").json()
    assert board["deadlines"] == {"approaching": 1, "overdue": 1, "window_hours": 48} and board["critical_unresolved"] == 1
    rows = {i["id"]: i for i in client.get("/api/v1/emails").json()["items"]}
    assert rows[ids["promotion"]]["deadline"] is None and rows[ids["overdue"]]["deadline"] == "2026-12-15T18:29:00Z"
    error(client.get("/api/v1/emails", params={"deadline_status": "soon"}), 422, "validation_error")


def test_list_rows_match_the_single_email_review(client):
    analyze(client)
    analyze(client, subject="Re: Refund for ORD-10101", body="Any update?", received_at="2026-12-16T10:00:00+05:30", message_id="<m2@example.com>", in_reply_to="<m1@example.com>")
    for row in client.get("/api/v1/emails").json()["items"]:
        review = client.get(f"/api/v1/emails/{row['id']}").json()
        evidence = review["prediction"]["priority"]["factors"]["deadline"]["evidence"]
        assert row["deadline"] == (evidence[0]["deadline"].replace("+00:00", "Z") if evidence else None)
        assert (row["message_count"], row["customer_follow_ups"]) == (review["conversation"]["message_count"], review["conversation"]["customer_follow_ups"]) == (2, 1)
        assert review["email"]["body"].split()[0] in row["preview"]
        assert row["task_state"] == (review["workflows"][0]["state"] if review["workflows"] else None)


def test_workflow_filters_and_email_facts(client):
    ids = seed_deadlines(client)
    get = lambda **p: client.get("/api/v1/workflows", params=p).json()  # noqa: E731
    overdue = get(deadline_status="overdue")
    assert {t["email_id"] for t in overdue["items"]} == {ids["overdue"], ids["resolved"]} and overdue["total"] == len(overdue["items"])
    critical = get(priority="CRITICAL")["items"]
    assert {t["email_id"] for t in critical} == {ids["none"]} and critical[0]["email_subject"] == "Case 6" and critical[0]["due_at"] is None
    assert {t["email_id"] for t in get(search="s2@example")["items"]} == {ids["approaching"]} and get(search="%")["total"] == 0
    task = overdue["items"][0]
    done = client.patch(f"/api/v1/workflows/{task['id']}", json={"state": "RESOLVED"}).json()
    assert done["email_subject"] == task["email_subject"] and done["due_at"] == task["due_at"]
    assert get(deadline_status="overdue")["total"] == overdue["total"] - 1


def test_simulated_dashboard_ignores_cases_that_have_not_started(client):
    seed_deadlines(client)
    analyze(client, sender="late@example.com", subject="Later case", body="Please send the price list.", received_at="2026-12-18T10:00:00+05:30", message_id="<late@example.com>")
    assert client.get("/api/v1/dashboard").json()["open_conversations"] == 7
    result = client.post("/api/v1/simulation/advance", json={"hours": 1, "start_at": "2026-12-14T11:00:00+05:30"}).json()
    board = client.get("/api/v1/dashboard").json()
    assert board["open_conversations"] == 6 and result["open_cases_recalculated"] <= 6
    assert board["deadlines"]["overdue"] == 0 and board["deadlines"]["approaching"] >= 2  # "tomorrow" is still ahead
    client.post("/api/v1/simulation/reset")
    assert client.get("/api/v1/dashboard").json()["open_conversations"] == 7


def test_audit_details_keep_unverifiable_checks_apart(client):
    audit = client.get("/api/v1/analytics").json()["leakage_audit"]
    by_status = {s: {c["check"] for c in audit["checks"] if c["status"] == s} for s in ("PASS", "NOT_VERIFIABLE")}
    assert audit["status"] == "PASS" and {"exact_text_overlap", "template_overlap", "forbidden_features_rejected"} <= by_status["PASS"]
    assert "conversation_overlap_public_dataset" in by_status["NOT_VERIFIABLE"] and set(audit["split_counts"]) == {"train", "validation", "test"}
