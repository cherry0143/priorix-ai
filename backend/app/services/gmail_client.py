"""Google sign-in and read-only Gmail requests. This is the only module that talks to Google."""
from __future__ import annotations

import base64
import hashlib
import re
import time
from collections.abc import Iterator
from datetime import datetime, timezone
from email.errors import HeaderParseError
from email.header import decode_header, make_header
from email.utils import getaddresses
from urllib.parse import urlencode

import httpx
from pydantic import ValidationError

from app.schemas.email import EmailInput, parse_address
from app.services.preprocessing import html_to_text

SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
IDENTITY = "openid email"
USERINFO = "https://openidconnect.googleapis.com/v1/userinfo"
AUTHORIZE = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
REVOKE = "https://oauth2.googleapis.com/revoke"
API = "https://gmail.googleapis.com/gmail/v1/users/me"


class GmailError(Exception):
    """`str(error)` is shown to the user, so it never contains anything Google returned.
    `code` says the same in a web address, which must not carry personal data."""

    def __init__(self, message: str, code: str = "failed", reconnect: bool = False):
        super().__init__(message)
        self.code, self.reconnect = code, reconnect


class GmailClient:
    def __init__(self, client_id: str, client_secret: str, redirect_uri: str, http: httpx.Client | None = None, retry_seconds: float = 1.0):
        self.client_id, self.client_secret, self.redirect_uri = client_id, client_secret, redirect_uri
        self.http = http or httpx.Client(timeout=30)
        self.retry_seconds = retry_seconds

    # ------------------------------------------------------------------ permission
    def _permission_page(self, scope: str, state: str, verifier: str, **extra: str) -> str:
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        return f"{AUTHORIZE}?" + urlencode({
            "client_id": self.client_id, "redirect_uri": self.redirect_uri, "response_type": "code", "scope": scope, "state": state, **extra,
            "code_challenge": challenge, "code_challenge_method": "S256"})

    def authorize_url(self, address: str, state: str, verifier: str) -> str:
        return self._permission_page(SCOPE, state, verifier, access_type="offline", prompt="consent", login_hint=address)

    def sign_in_url(self, state: str, verifier: str) -> str:
        """Asks only who the person is, not for any mail."""
        return self._permission_page(IDENTITY, state, verifier, prompt="select_account")

    def identify(self, code: str, verifier: str) -> dict:
        """Who signed in at Google. Asked of Google directly, so nothing the browser sent is trusted."""
        answer = self._token({"grant_type": "authorization_code", "code": code, "code_verifier": verifier, "redirect_uri": self.redirect_uri})
        response = self._send("GET", USERINFO, headers={"Authorization": f"Bearer {answer['access_token']}"})
        person = response.json() if response.is_success else {}
        if not person.get("sub") or not person.get("email") or person.get("email_verified") is not True:
            raise GmailError("Google did not confirm an email address.", "no_permission")
        return person

    def exchange(self, code: str, verifier: str) -> tuple[str, str]:
        """Returns (refresh token, access token)."""
        answer = self._token({"grant_type": "authorization_code", "code": code, "code_verifier": verifier, "redirect_uri": self.redirect_uri})
        if SCOPE not in answer.get("scope", "").split() or "refresh_token" not in answer:
            raise GmailError("Permission to read Gmail was not given. Connect again and tick the Gmail box.", "no_permission")
        return answer["refresh_token"], answer["access_token"]

    def access_token(self, refresh_token: str) -> str:
        return self._token({"grant_type": "refresh_token", "refresh_token": refresh_token})["access_token"]

    def _token(self, form: dict) -> dict:
        response = self._send("POST", TOKEN, data={"client_id": self.client_id, "client_secret": self.client_secret, **form})
        if response.is_success:
            return response.json()
        reason = self._reason(response)
        if reason == "invalid_grant":
            raise GmailError("Google ended this connection. Connect Gmail again.", reconnect=True)
        if reason in ("invalid_client", "unauthorized_client"):
            raise GmailError("Google did not accept the client ID or secret in backend/.env.", "client_setup")
        raise GmailError("Google refused the connection. Try again.")

    def revoke(self, refresh_token: str) -> None:
        self._send("POST", REVOKE, data={"token": refresh_token})

    # ------------------------------------------------------------------ mail
    def address(self, access_token: str) -> str:
        return self._get("/profile", access_token)["emailAddress"].lower()

    def message_ids(self, access_token: str, since: datetime, limit: int | None) -> list[str]:
        """Inbox messages received since then, newest first."""
        found: list[str] = []
        page: str | None = None
        while True:
            query = {"labelIds": "INBOX", "q": f"after:{int(since.timestamp())}", "maxResults": 500, **({"pageToken": page} if page else {})}
            answer = self._get("/messages", access_token, query)
            found += [m["id"] for m in answer.get("messages", [])]
            page = answer.get("nextPageToken")
            if not page or (limit and len(found) >= limit):
                return found[:limit] if limit else found

    def message(self, access_token: str, message_id: str) -> dict | None:
        """One message without its attachments, or None when it was deleted meanwhile."""
        return self._get(f"/messages/{message_id}", access_token, {"format": "full"}, missing_ok=True)

    def _get(self, path: str, access_token: str, query: dict | None = None, missing_ok: bool = False):
        response = self._send("GET", API + path, params=query, headers={"Authorization": f"Bearer {access_token}"})
        if response.is_success:
            return response.json()
        if response.status_code == 404 and missing_ok:
            return None
        reason = self._reason(response)
        if reason in ("accessNotConfigured", "SERVICE_DISABLED"):
            raise GmailError("The Gmail API is not enabled in your Google Cloud project.", "api_disabled")
        if response.status_code == 401 or reason == "insufficientPermissions":
            raise GmailError("Google ended this connection. Connect Gmail again.", reconnect=True)
        raise GmailError("Gmail did not answer as expected. It will be tried again.")

    def _send(self, method: str, url: str, **kwargs) -> httpx.Response:
        for attempt in range(4):
            try:
                response = self.http.request(method, url, **kwargs)
            except httpx.HTTPError as exc:
                if attempt == 3 or method == "POST":  # a sign-in code works only once
                    raise GmailError("Google could not be reached. Check the internet connection.", "unreachable") from exc
            else:
                busy = response.status_code == 429 or response.status_code >= 500 or (
                    response.status_code == 403 and self._reason(response) in ("rateLimitExceeded", "userRateLimitExceeded"))
                if not busy or attempt == 3 or method == "POST":
                    return response
            time.sleep(self.retry_seconds * 2 ** attempt)
        raise AssertionError("unreachable")

    @staticmethod
    def _reason(response: httpx.Response) -> str:
        try:
            error = response.json().get("error")
            return error if isinstance(error, str) else error["errors"][0]["reason"]
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            return ""


# ---------------------------------------------------------------------- one message
def _parts(part: dict) -> Iterator[dict]:
    yield part
    for child in part.get("parts", []):
        yield from _parts(child)


def _header(headers: dict[str, str], name: str) -> str:
    value = re.sub(r"\s+", " ", headers.get(name, "")).strip()
    try:
        return str(make_header(decode_header(value))) if "=?" in value else value
    except (HeaderParseError, LookupError, UnicodeError):
        return value


def _text(part: dict) -> str:
    raw = base64.urlsafe_b64decode(part["body"]["data"] + "===")
    try:
        return raw.decode("utf-8")  # Gmail usually converts to UTF-8 but leaves the original charset in the header
    except UnicodeDecodeError:
        content_type = next((h["value"] for h in part.get("headers", []) if h["name"].lower() == "content-type"), "")
        charset = re.search(r"charset=\"?([\w.:-]+)", content_type, re.I)
        try:
            return raw.decode(charset.group(1) if charset else "cp1252", errors="replace")
        except LookupError:
            return raw.decode("utf-8", errors="replace")


def _addresses(value: str) -> list[str]:
    valid = []
    for _, address in getaddresses([value]):
        try:
            valid.append(parse_address(address))
        except ValueError:
            continue
    return list(dict.fromkeys(valid))


def to_email_input(message: dict, max_body_chars: int) -> EmailInput | None:
    """The same input a CSV row gives, or None when the message has no usable sender."""
    payload = message.get("payload", {})
    headers: dict[str, str] = {}
    for h in payload.get("headers", []):
        headers.setdefault(h["name"].lower(), h["value"])
    bodies = {"text/plain": "", "text/html": ""}
    for part in _parts(payload):
        kind = part.get("mimeType", "")
        if kind in bodies and not part.get("filename") and part.get("body", {}).get("data") and not bodies[kind]:
            bodies[kind] = _text(part)
    body = bodies["text/plain"].strip() or html_to_text(bodies["text/html"]) or message.get("snippet", "")
    body = re.sub(r"[ \t]+\n", "\n", body.replace("\r\n", "\n").replace("\x00", ""))
    body = re.sub(r"\n{3,}", "\n\n", body).strip()[:max_body_chars]
    sender, identity, reply = _addresses(_header(headers, "from")), _header(headers, "message-id"), re.findall(r"<[^<>\s]+>", headers.get("in-reply-to", ""))
    try:
        return EmailInput(
            sender=sender[0] if sender else "", recipients=_addresses(f"{_header(headers, 'to')}, {_header(headers, 'cc')}")[:100],
            subject=_header(headers, "subject")[:2000] or ("" if body else "(no subject)"), body=body,
            received_at=datetime.fromtimestamp(int(message["internalDate"]) / 1000, timezone.utc),
            message_id=identity if len(identity) <= 300 else None, in_reply_to=reply[0] if reply and len(reply[0]) <= 300 else None,
            references=re.findall(r"<[^<>\s]+>", headers.get("references", ""))[-100:])
    except (ValidationError, KeyError, ValueError):
        return None
