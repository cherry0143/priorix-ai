import logging

import pytest

from app.core.logging_config import RedactingFormatter, redact
from app.services.preprocessing import build_model_text, clean_email, content_hash, normalize_subject, to_plain_text


def test_html_is_converted_and_scripts_removed():
    text = to_plain_text("<html><head><style>p{}</style></head><body><p>Hello&nbsp;<b>team</b></p><script>alert(1)</script><p>Bye</p></body></html>")
    assert "Hello team" in text and "Bye" in text
    assert "alert" not in text and "p{}" not in text


def test_plain_text_with_angle_brackets_is_not_treated_as_html():
    assert to_plain_text("value < 5 and <name> stays") == "value < 5 and <name> stays"


def test_literal_newline_sequences_from_the_dataset_are_decoded():
    assert to_plain_text("Dear team,\\n\\nHelp") == "Dear team,\n\nHelp"


@pytest.mark.parametrize("value", [None, "", "   ", "\u200b"])
def test_empty_values(value):
    assert to_plain_text(value) == ""
    assert build_model_text(value, value) == ""


def test_quoted_history_is_masked_but_offsets_survive():
    body = "Thanks, noted.\n> The server is down\nOn Mon, Dec 14, 2026 Asha wrote:\nplease refund"
    clean = clean_email("Re: Hi", body)
    assert len(clean.body_new) == len(clean.body)
    assert "server" not in clean.body_new and "refund" not in clean.body_new
    assert "server" not in clean.model_text


def test_html_blockquote_is_treated_as_quoted():
    clean = clean_email("Re: x", "<p>All fine</p><blockquote>server is down</blockquote>")
    assert "server" in clean.body and "server" not in clean.body_new


def test_subject_prefixes_are_removed():
    assert normalize_subject("RE: Fwd: Re[2]: Invoice  Problem ") == "invoice problem"


def test_content_hash_ignores_case_and_punctuation():
    assert content_hash("Hello!", "Please  REFUND me") == content_hash("hello", "please refund me.")
    assert content_hash("a", "b") != content_hash("a", "c")


def test_unicode_and_currency_are_preserved():
    assert "₹24,500" in to_plain_text("राशि ₹24,500 café")


def test_sensitive_values_are_redacted_in_logs():
    output = redact("from asha@example.com card 4111 1111 1111 1111 phone +91 98765 43210 password: hunter2")
    for secret in ("asha@example.com", "4111", "98765", "hunter2"):
        assert secret not in output
    record = logging.LogRecord("x", logging.INFO, "f", 1, "user %s", ("a@b.example",), None)
    assert "a@b.example" not in RedactingFormatter("%(message)s").format(record)
