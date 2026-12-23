"""ASGI middleware: request size limit and optional loopback-only access."""
from __future__ import annotations

import ipaddress
import json

from starlette.types import ASGIApp, Message, Receive, Scope, Send


async def _reject(send: Send, status: int, code: str, message: str) -> None:
    body = json.dumps({"error": {"code": code, "message": message, "details": None}}).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})


class _TooLarge(Exception):
    pass


class RequestSizeLimit:
    def __init__(self, app: ASGIApp, max_bytes: int):
        self.app, self.max_bytes = app, max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        declared = dict(scope["headers"]).get(b"content-length", b"0")
        if declared.isdigit() and int(declared) > self.max_bytes:
            return await _reject(send, 413, "payload_too_large", f"Request exceeds {self.max_bytes} bytes")
        received, started = 0, False

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > self.max_bytes:
                raise _TooLarge
            return message

        async def tracked_send(message: Message) -> None:
            nonlocal started
            started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracked_send)
        except _TooLarge:
            if not started:
                await _reject(send, 413, "payload_too_large", f"Request exceeds {self.max_bytes} bytes")


class LocalOnly:
    """Accept loopback clients using a loopback Host header (blocks DNS rebinding too)."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            host = dict(scope["headers"]).get(b"host", b"").decode("latin-1").lower()
            name = host[1:host.find("]")] if host.startswith("[") else host.split(":")[0]
            client = (scope.get("client") or ("", 0))[0]
            if not self._loopback(client) or not (name == "localhost" or self._loopback(name)):
                return await _reject(send, 403, "local_only", "This server only accepts local requests")
        await self.app(scope, receive, send)

    @staticmethod
    def _loopback(value: str) -> bool:
        try:
            return ipaddress.ip_address(value).is_loopback
        except ValueError:
            return False


class SameSiteWrites:
    """Refuse changes sent by another website using the visitor's sign-in cookie.

    Browsers report where a request comes from in Sec-Fetch-Site, which survives proxies and tunnels.
    Other local pages count as same-site, so those must also be on the CORS list. Tools that send no
    such header are not browsers and carry no cookie of a visitor.
    """

    def __init__(self, app: ASGIApp, origins: list[str]):
        self.app, self.origins = app, set(origins)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] not in ("GET", "HEAD", "OPTIONS"):
            headers = dict(scope["headers"])
            site, origin = headers.get(b"sec-fetch-site", b""), headers.get(b"origin", b"").decode("latin-1")
            if site == b"cross-site" or (site == b"same-site" and origin not in self.origins):
                return await _reject(send, 403, "cross_site", "This change was sent from another website")
        await self.app(scope, receive, send)


class SafeHeaders:
    """Personal answers are not cached, guessed to be another type, or shown inside other pages."""

    HEADERS = [(b"cache-control", b"no-store"), (b"x-content-type-options", b"nosniff"), (b"x-frame-options", b"DENY"), (b"referrer-policy", b"no-referrer")]

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                message = {**message, "headers": [*message.get("headers", []), *self.HEADERS]}
            await send(message)

        await self.app(scope, receive, with_headers if scope["type"] == "http" else send)
