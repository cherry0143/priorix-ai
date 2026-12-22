from app.repositories.conversation_repository import load_cases
from app.services.conversation_service import summarize
from tests.conftest import MONDAY


def test_headers_confirm_a_thread(send):
    first = send("The export fails.", "Export", message_id="<a@example.com>")
    reply = send("We are checking.", "Completely different", 2, sender="support@example.com", recipients=["asha.rao@example.com"], in_reply_to="<a@example.com>")
    assert reply.conversation_id == first.conversation_id and reply.match_type == "CONFIRMED"


def test_reference_id_needs_matching_participants(send):
    first = send("Order ORD-55555 is late.", "Late order")
    same = send("Asking again about ORD-55555.", "Parcel", 24)
    stranger = send("My order ORD-55555 has a scratch.", "Scratch", 25, sender="other@example.com")
    assert same.conversation_id == first.conversation_id and same.match_type == "CONFIRMED"
    assert stranger.conversation_id != first.conversation_id


def test_same_subject_and_sender_is_probable(send):
    first = send("The lift is noisy.", "Noise in tower B")
    again = send("Adding a recording for you.", "Re: Noise in tower B", 5)
    assert again.conversation_id == first.conversation_id and again.match_type == "PROBABLE"


def test_same_subject_from_another_sender_is_separate(send):
    assert send("a b c", "Noise in tower B").conversation_id != send("d e f", "Noise in tower B", 1, sender="b@example.com").conversation_id


def test_different_references_are_not_merged(send):
    first = send("Please check invoice INV-11111 for us.", "Invoice check")
    second = send("Please check invoice INV-22222 for us.", "Invoice check", 1)
    assert first.conversation_id != second.conversation_id and second.duplicate_of_id is None


def test_short_message_with_two_open_cases_is_flagged(send):
    send("The projector lamp is broken in room 4.", "Projector")
    send("Payslip for October has a mistake.", "Payslip", 1)
    follow_up = send("Any update?", "", 30)
    assert follow_up.match_type == "PROBABLE" and follow_up.needs_review


def test_older_message_uploaded_after_its_reply_joins_the_thread(send):
    reply = send("Yes, please go ahead.", "Re: Plan", 5, in_reply_to="<parent@example.com>", message_id="<child@example.com>")
    parent = send("Shall we start?", "Plan", 0, sender="lead@example.com", message_id="<parent@example.com>")
    assert parent.conversation_id == reply.conversation_id


def test_follow_up_count_ignores_auto_replies_agents_and_duplicates(send, session):
    send("The scanner in lab 2 is broken, please fix the scanner.", "Scanner", message_id="<1@x.example>")
    send("I am out of office until Monday.", "Automatic reply: Scanner", 1, in_reply_to="<1@x.example>")
    send("We are looking into it.", "Re: Scanner", 2, sender="support@example.com", recipients=["asha.rao@example.com"], in_reply_to="<1@x.example>")
    copy = send("The scanner in lab 2 is broken, please fix the scanner.", "Scanner", 3)
    last = send("Any update?", "Re: Scanner", 30, in_reply_to="<1@x.example>")
    assert copy.duplicate_of_id is not None
    state = summarize(load_cases(session, [last.conversation_id])[last.conversation_id], last.received_at)
    assert state["message_count"] == 5 and state["customer_follow_ups"] == 1 and state["unresolved_hours"] == 30
    assert state["first_message_at"] == MONDAY


def test_resolution_and_reopening(send, session):
    send("The scanner is broken.", "Scanner", message_id="<1@x.example>")
    send("The issue has been resolved, thank you.", "Re: Scanner", 10, in_reply_to="<1@x.example>")
    back = send("The same problem is back.", "Re: Scanner", 40, in_reply_to="<1@x.example>")
    case = load_cases(session, [back.conversation_id])[back.conversation_id]
    assert [e.event_type for e in case.events] == ["RESOLVED", "REOPENED"]
    assert summarize(case, back.received_at)["status"] == "REOPENED"


def test_exact_copy_is_a_duplicate_without_new_tasks(send):
    first = send("Please send the invoice INV-12345 again.", "Invoice copy")
    copy = send("Please send the invoice INV-12345 again.", "Invoice copy", 0.2)
    assert first.workflows and copy.duplicate_of_id == first.id and copy.workflows == []


def test_staff_reply_does_not_inherit_the_customers_waiting(send):
    send("The scanner is broken.", "Scanner", message_id="<1@x.example>")
    send("Any update?", "Re: Scanner", 60, in_reply_to="<1@x.example>")
    reply = send("We are looking into it.", "Re: Scanner", 61, sender="support@example.com", recipients=["asha.rao@example.com"], in_reply_to="<1@x.example>")
    assert reply.current_level == "LOW"
