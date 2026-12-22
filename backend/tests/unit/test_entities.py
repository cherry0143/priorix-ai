from datetime import datetime, timedelta

import pytest

from app.services.entity_extractor import deadlines
from app.services.preprocessing import clean_email
from tests.conftest import IST, MONDAY


@pytest.fixture
def extract(extractor):
    return lambda body, subject="", at=MONDAY: extractor.extract(clean_email(subject, body), at)


def of(entities, kind):
    return [e for e in entities if e.entity_type == kind]


def local(entity):
    return datetime.fromisoformat(entity.normalized_value).astimezone(IST)


@pytest.mark.parametrize("text,expected", [
    ("₹24,500", "INR 24500.00"), ("Rs. 1,45,000/-", "INR 145000.00"), ("Rs 500", "INR 500.00"), ("INR 2.5 lakh", "INR 250000.00"),
    ("₹1.2 crore", "INR 12000000.00"), ("5 lakhs", "INR 500000.00"), ("$1,250.75", "USD 1250.75"), ("€300", "EUR 300.00"), ("99 USD", "USD 99.00"),
])
def test_currency(extract, text, expected):
    assert [e.normalized_value for e in of(extract(f"The amount is {text} in total."), "MONETARY_AMOUNT")] == [expected]


def test_lakhs_of_people_is_not_money(extract):
    assert of(extract("We serve 2 lakh customers"), "MONETARY_AMOUNT") == []


@pytest.mark.parametrize("text,kind,expected", [
    ("invoice INV-20481", "INVOICE_NUMBER", "INV-20481"), ("Invoice no: 88231", "INVOICE_NUMBER", "88231"), ("ticket TKT-10001", "TICKET_NUMBER", "TKT-10001"),
    ("order ORD-55512", "ORDER_ID", "ORD-55512"), ("order #778812", "ORDER_ID", "778812"), ("under PO-90011", "PURCHASE_ORDER", "PO-90011"),
    ("ref REF-2026-114", "REFERENCE_ID", "REF-2026-114"),
])
def test_reference_ids(extract, text, kind, expected):
    assert [e.normalized_value for e in of(extract(f"About {text}, please check."), kind)] == [expected]


@pytest.mark.parametrize("text", ["I want to order 12 chairs", "The invoice is wrong", "invoice dated 12/12/2026", "in order to 2026"])
def test_ordinary_words_are_not_reference_ids(extract, text):
    kinds = {e.entity_type for e in extract(text)}
    assert not kinds & {"ORDER_ID", "INVOICE_NUMBER"}


def test_offsets_point_at_the_original_text(extract):
    body = "Hello,\n\nPlease refund ₹500 for ORD-12345 by tomorrow.\n\nRegards,\nPriya Sharma"
    clean = clean_email("Refund ORD-12345", body)
    entities = extract(body, "Refund ORD-12345")
    assert len(entities) >= 4
    for e in entities:
        source = clean.subject if e.field == "subject" else clean.body
        assert source[e.start:e.end] == e.original_value


@pytest.mark.parametrize("text,expected", [
    ("Please send it by tomorrow", datetime(2026, 12, 15, 23, 59)),
    ("Please send it before 5 PM", datetime(2026, 12, 14, 17, 0)),
    ("Please send it before 5 PM tomorrow", datetime(2026, 12, 15, 17, 0)),
    ("Please send it by tomorrow at 11:30 am", datetime(2026, 12, 15, 11, 30)),
    ("Please reply within 48 hours", datetime(2026, 12, 16, 10, 0)),
    ("Please reply within two hours", datetime(2026, 12, 14, 12, 0)),
    ("Please reply by next Monday", datetime(2026, 12, 21, 23, 59)),
    ("Please reply by Friday", datetime(2026, 12, 18, 23, 59)),
    ("The deadline is 20 December 2026", datetime(2026, 12, 20, 23, 59)),
    ("The deadline is 5th of January", datetime(2027, 1, 5, 23, 59)),
    ("Payment is due on 05/01/2027", datetime(2027, 1, 5, 23, 59)),
    ("Payment is due on 2027-01-05", datetime(2027, 1, 5, 23, 59)),
    ("Please finish this by EOD", datetime(2026, 12, 14, 18, 0)),
    ("Please finish this by end of month", datetime(2026, 12, 31, 23, 59)),
])
def test_deadlines_are_relative_to_the_received_time(extract, text, expected):
    found = deadlines(extract(text + "."))
    assert [local(e).replace(second=0, microsecond=0, tzinfo=None) for e in found] == [expected]
    assert found[0].attributes["role"] == "REQUESTED_DEADLINE"


def test_normalized_dates_are_utc(extract):
    assert deadlines(extract("Send it before 5 PM."))[0].normalized_value == "2026-12-14T11:30:00+00:00"


def test_time_already_passed_moves_to_next_day_and_is_ambiguous(extract):
    found = deadlines(extract("Send it before 9 AM."))[0]
    assert local(found) == MONDAY.replace(hour=9) + timedelta(days=1)
    assert found.attributes["ambiguous"]


@pytest.mark.parametrize("text,role", [
    ("We have a meeting on Friday at 3 PM", "MEETING_DATE"), ("I paid the amount on 2 December", "HISTORICAL_DATE"), ("I ordered it 3 days ago", "HISTORICAL_DATE"),
    ("We will send the file by Friday", "COMMITMENT_DATE"), ("The deadline was 1 December and we met it", "HISTORICAL_DATE"),
])
def test_dates_that_are_not_deadlines(extract, text, role):
    entities = extract(text + ".")
    assert deadlines(entities) == []
    assert role in {e.attributes.get("role") for e in of(entities, "DATE")}


def test_past_due_and_unpaid_is_an_overdue_deadline(extract):
    found = deadlines(extract("The bill was due on 10 December and is still unpaid."))
    assert local(found[0]).date() == datetime(2026, 12, 10).date()
    assert found[0].attributes["overdue_when_received"]


def test_no_date_gives_no_deadline(extract):
    assert deadlines(extract("Please send the report when you can.")) == []


def test_impossible_date_is_not_invented(extract):
    assert deadlines(extract("Please send by 45 December.")) == []


def test_names_from_signature_and_greeting(extract):
    values = {e.normalized_value for e in of(extract("Dear Rahul,\n\nPlease check.\n\nRegards,\nPriya Sharma"), "PERSON")}
    assert values == {"Rahul", "Priya Sharma"}


def test_naive_received_time_is_rejected(extract):
    with pytest.raises(ValueError):
        extract("hi", at=datetime(2026, 12, 14))


def test_indian_cities_are_locations_and_closing_lines_are_names(extract):
    entities = extract("The Nagpur office is closed.\n\nKavya Khan\nSuvarna Textiles")
    assert [e.normalized_value for e in of(entities, "LOCATION")] == ["Nagpur"]
    assert [e.normalized_value for e in of(entities, "PERSON")] == ["Kavya Khan"]


def test_company_name_is_an_organization(extract, extractor):
    if not extractor.ready:
        pytest.skip("spaCy model is not installed")
    assert "Infosys" in {e.normalized_value for e in of(extract("We signed a contract with Infosys last year."), "ORGANIZATION")}
