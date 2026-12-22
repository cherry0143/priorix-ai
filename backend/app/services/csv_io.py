"""CSV parsing for uploads and formula-safe CSV export."""
from __future__ import annotations

import csv
import io
from datetime import datetime
from zoneinfo import ZoneInfo

import dateparser
from pydantic import ValidationError

from app.config import Settings
from app.core.exceptions import InvalidInputError, PayloadTooLargeError
from app.schemas.email import EmailInput

REQUIRED = ("sender", "subject", "body", "received_at")
OPTIONAL = ("recipients", "message_id", "in_reply_to", "references")


def parse_timestamp(value: str, default_zone: str) -> datetime:
    """ISO 8601 first, then common day-first formats. Naive values use the application timezone."""
    value = value.strip()
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        parsed = dateparser.parse(value, languages=["en"], settings={"DATE_ORDER": "DMY", "STRICT_PARSING": True}) if value else None
    if parsed is None:
        raise ValueError("received_at is not a valid date")
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=ZoneInfo(default_zone))


def parse_upload(content: bytes, settings: Settings) -> tuple[list[EmailInput], list[dict], list[str]]:
    """Return (valid emails, row errors, ignored columns). Labels in extra columns are never read."""
    if len(content) > settings.max_upload_bytes:
        raise PayloadTooLargeError(f"File exceeds {settings.max_upload_bytes} bytes")
    if not content.strip():
        raise InvalidInputError("The file is empty")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise InvalidInputError("The file is not valid UTF-8 CSV") from exc
    if "\x00" in text:
        raise InvalidInputError("The file contains binary data")
    csv.field_size_limit(max(settings.max_body_chars * 4, 131072))
    reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    try:
        header = [(h or "").strip().lower() for h in reader.fieldnames or []]
        reader.fieldnames = header
        if missing := [c for c in REQUIRED if c not in header]:
            raise InvalidInputError("Required columns are missing", {"missing": missing, "required": list(REQUIRED), "optional": list(OPTIONAL)})
        if len(set(header)) != len(header):
            raise InvalidInputError("Column names are duplicated")
        rows = []
        for row in reader:
            rows.append(row)
            if len(rows) > settings.max_upload_rows:
                raise PayloadTooLargeError(f"File has more than {settings.max_upload_rows} rows")
    except csv.Error as exc:
        raise InvalidInputError("The file is not well-formed CSV") from exc
    if not rows:
        raise InvalidInputError("The file has no data rows")

    emails, errors = [], []
    for number, row in enumerate(rows, start=2):
        try:
            if None in row or any(row[c] is None for c in REQUIRED):
                raise ValueError("row has a different number of columns than the header")
            if len(row["body"]) > settings.max_body_chars:
                raise ValueError(f"body exceeds {settings.max_body_chars} characters")
            split = lambda name: [v.strip() for v in (row.get(name) or "").replace(",", ";").split(";") if v.strip()]  # noqa: E731
            emails.append(EmailInput(
                sender=row["sender"], subject=row["subject"], body=row["body"],
                received_at=parse_timestamp(row["received_at"], settings.default_timezone),
                recipients=split("recipients"), message_id=row.get("message_id") or None, in_reply_to=row.get("in_reply_to") or None,
                references=(row.get("references") or "").replace(";", " ").split()))
        except ValidationError as exc:  # report the field and reason, never the content
            first = exc.errors()[0]
            errors.append({"row": number, "field": ".".join(map(str, first["loc"])) or None, "error": first["msg"]})
        except ValueError as exc:
            errors.append({"row": number, "field": None, "error": str(exc)})
    return emails, errors, sorted(set(header) - set(REQUIRED) - set(OPTIONAL) - {""})


def safe_cell(value) -> str:
    """Neutralise spreadsheet formulas by prefixing risky cells with an apostrophe."""
    text = "" if value is None else str(value)
    return "'" + text if text.lstrip()[:1] in ("=", "+", "-", "@") or text[:1] in ("\t", "\r") else text


def write_csv(header: list[str], rows) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows([safe_cell(v) for v in row] for row in rows)
    return buffer.getvalue()
