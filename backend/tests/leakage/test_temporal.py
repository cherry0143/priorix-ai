"""Predictions for time T may only use information available at T."""
from datetime import timedelta

from app.repositories.conversation_repository import load_cases
from app.repositories.email_repository import latest_prediction
from app.services.conversation_service import build_context
from tests.conftest import MONDAY

FIRST = dict(body="Please refund my payment of ₹24,500 for order ORD-10101.", subject="Refund", message_id="<r@x.example>")


def test_later_messages_and_resolutions_do_not_change_a_past_score(container, session, send):
    first = send(**FIRST)
    prediction = latest_prediction(session, first.id)
    at_arrival = container.pipeline.score_at(session, first, prediction, first.received_at)
    assert at_arrival.score == prediction.priority_score
    send("Any update?", "Re: Refund", 30, in_reply_to="<r@x.example>")
    send("I have received the refund, thank you.", "Re: Refund", 60, in_reply_to="<r@x.example>")
    session.expire_all()
    assert container.pipeline.score_at(session, first, prediction, first.received_at).as_dict() == at_arrival.as_dict()


def test_context_ignores_future_messages_and_events(session, send):
    first = send(**FIRST)
    send("Any update?", "Re: Refund", 30, in_reply_to="<r@x.example>")
    send("I have received the refund, thank you.", "Re: Refund", 60, in_reply_to="<r@x.example>")
    case = load_cases(session, [first.conversation_id])[first.conversation_id]
    states = {h: build_context(case, MONDAY + timedelta(hours=h)) for h in (1, 31, 61)}
    assert (states[1].status, states[1].follow_ups) == ("OPEN", 0)
    assert (states[31].status, states[31].follow_ups) == ("OPEN", 1)
    assert states[61].status == "RESOLVED"


def test_out_of_order_upload_does_not_see_the_future(send, session):
    """The later follow-up is stored first; the earlier email must not count it."""
    send("Any update on ORD-10101?", "Refund", 48)
    early = send(**FIRST)
    points = latest_prediction(session, early.id).priority_details["factors"]
    assert points["follow_ups"]["points"] == 0 and points["unresolved_duration"]["points"] == 0


def test_email_never_matches_itself_or_a_later_email(client, send):
    a = send("The projector in the board room shows a purple tint.", "Projector tint")
    b = send("The projector in the board room shows a purple tint again.", "Projector tint again", 5, sender="b@example.com")
    c = send("The projector in the board room shows a purple tint today.", "Projector tint today", 9, sender="c@example.com")
    ids = lambda e: {i["email_id"] for i in client.get(f"/api/v1/emails/{e.id}/similar", params={"minimum": 0}).json()["items"]}  # noqa: E731
    assert ids(a) == set()
    assert ids(b) == {a.id}
    assert ids(c) == {a.id, b.id}


def test_human_corrections_do_not_influence_later_predictions(client, container, session, send):
    body = "Please correct the invoice amount for the bank transaction charge."
    before = send(body, "Billing", sender="one@example.com")
    client.post("/api/v1/feedback", json={"email_id": before.id, "corrected_category": "Human Resources", "corrected_priority": "CRITICAL"}).raise_for_status()
    after = send(body, "Billing", sender="two@example.com")
    p, q = latest_prediction(session, before.id), latest_prediction(session, after.id)
    assert (p.category, p.priority_score, p.category_details["probability"]) == (q.category, q.priority_score, q.category_details["probability"])
    recalculated = container.pipeline.score_at(session, before, p, before.received_at)
    assert recalculated.score == p.priority_score


def test_labels_cannot_be_sent_to_inference(client):
    payload = {"sender": "a@example.com", "subject": "x", "body": "y", "received_at": "2026-12-14T10:00:00+05:30", "priority": "CRITICAL"}
    response = client.post("/api/v1/emails/analyze", json=payload)
    assert response.status_code == 422 and "priority" in response.text


def test_label_columns_in_an_upload_are_ignored(client):
    header = "sender,subject,body,received_at,priority,queue\n"
    row = "a@example.com,Hello,Nice weather in the garden,2026-12-14T10:00:00+05:30,{},{}\n"
    first = client.post("/api/v1/emails/upload", files={"file": ("a.csv", header + row.format("critical", "Human Resources"))}).json()
    assert first["ignored_columns"] == ["priority", "queue"]
    second = client.post("/api/v1/emails/upload", files={"file": ("a.csv", header + row.format("low", "Billing"))}).json()
    assert second["skipped_existing"] == 1  # identical apart from labels, so it is the same email
