"""
Security, Request Size, Rate Limiting, Correlation ID & Observability Middleware — Phase 6.

Implemented as a raw ASGI middleware so WebSocket upgrades bypass HTTP body checks
without buffering bugs while all HTTP responses receive security headers and
structured correlation IDs (`X-Request-ID`).
"""

from __future__ import annotations

from collections import defaultdict, deque
import json
import re
import threading
import time
import uuid
from typing import Any, Callable

import structlog

from app.config import settings
from app.core.agent.providers import redact_secrets
from app.core.observability.metrics import metrics

logger = structlog.get_logger(__name__)

_SAFE_REQ_ID_RE = re.compile(r"[^A-Za-z0-9_.-]+")

_RATE_LIMITED_PREFIXES = (
    "/api/v1/auth",
    "/api/v1/circuit",
    "/api/v1/simulation",
    "/api/v1/agent",
    "/api/v1/export",
    "/api/v1/projects",
)


class SlidingWindowRateLimiter:
    """In-memory thread-safe per-client sliding window HTTP rate limiter."""

    def __init__(self, window_seconds: int = 60) -> None:
        self._window = window_seconds
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()

    def allow(self, key: str, limit: int) -> tuple[bool, int]:
        if limit <= 0:
            return True, 0
        now = time.monotonic()
        cutoff = now - self._window
        with self._lock:
            dq = self._buckets[key]
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= limit:
                retry_after = max(1, int(dq[0] + self._window - now) + 1)
                return False, retry_after
            dq.append(now)
            return True, 0


http_rate_limiter = SlidingWindowRateLimiter(window_seconds=60)


_DOCS_PATHS = frozenset({"/docs", "/docs/oauth2-redirect", "/redoc"})

_STRICT_CSP = (
    b"default-src 'self'; script-src 'self'; "
    b"style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    b"font-src 'self' data: https://fonts.gstatic.com; "
    b"img-src 'self' data: blob:; connect-src 'self' ws: wss:; worker-src 'self' blob:; "
    b"frame-ancestors 'none'"
)

_DOCS_CSP = (
    b"default-src 'self'; "
    b"script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    b"style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
    b"font-src 'self' data: https://fonts.gstatic.com; "
    b"img-src 'self' data: blob: https://fastapi.tiangolo.com https://cdn.jsdelivr.net; "
    b"connect-src 'self'; worker-src 'self' blob:; "
    b"frame-ancestors 'none'"
)


def _security_headers(path: str = "/") -> list[tuple[bytes, bytes]]:
    csp = _DOCS_CSP if path in _DOCS_PATHS else _STRICT_CSP
    headers: list[tuple[bytes, bytes]] = [
        (b"x-content-type-options", b"nosniff"),
        (b"x-frame-options", b"DENY"),
        (b"referrer-policy", b"strict-origin-when-cross-origin"),
        (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
        (b"x-xss-protection", b"0"),
        (b"content-security-policy", csp),
    ]
    if settings.is_production:
        headers.append(
            (b"strict-transport-security", b"max-age=31536000; includeSubDomains")
        )
    return headers


async def _send_json_error(
    send: Callable[..., Any],
    *,
    status_code: int,
    error_code: str,
    message: str,
    request_id: str,
    extra_headers: list[tuple[bytes, bytes]] | None = None,
) -> None:
    payload = json.dumps(
        {"error": error_code, "message": message, "request_id": request_id}
    ).encode("utf-8")
    headers: list[tuple[bytes, bytes]] = [
        (b"content-type", b"application/json"),
        (b"content-length", str(len(payload)).encode("ascii")),
        (b"x-request-id", request_id.encode("ascii")),
        *_security_headers(),
        *(extra_headers or []),
    ]
    await send({"type": "http.response.start", "status": status_code, "headers": headers})
    await send({"type": "http.response.body", "body": payload, "more_body": False})


class SecurityAndObservabilityMiddleware:
    """Enforces body size caps, HTTP rate limits, OWASP headers, X-Request-ID & request logs."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Callable[..., Any], send: Callable[..., Any]) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        t0 = time.perf_counter()
        raw_headers = {k.lower(): v for k, v in scope.get("headers", [])}
        req_id_raw = raw_headers.get(b"x-request-id", b"").decode("ascii", errors="ignore")
        cleaned_req_id = _SAFE_REQ_ID_RE.sub("", req_id_raw)[:64]
        request_id = cleaned_req_id or uuid.uuid4().hex

        path = scope.get("path", "/")
        method = scope.get("method", "GET")
        client = scope.get("client")
        client_ip = client[0] if client else "unknown"

        # 1. Request size guard (Content-Length check)
        content_len_raw = raw_headers.get(b"content-length")
        if content_len_raw is not None:
            try:
                content_len = int(content_len_raw.decode("ascii"))
                if content_len > settings.max_request_body_bytes:
                    metrics.record_http_request(413, (time.perf_counter() - t0) * 1000)
                    await _send_json_error(
                        send,
                        status_code=413,
                        error_code="PAYLOAD_TOO_LARGE",
                        message=f"Request payload exceeds {settings.max_request_body_bytes} byte limit.",
                        request_id=request_id,
                    )
                    return
            except ValueError:
                pass

        # 2. HTTP sliding-window rate limit on mutable / expensive API groups
        if any(path.startswith(prefix) for prefix in _RATE_LIMITED_PREFIXES):
            rate_key = f"{client_ip}:{path.split('/')[3] if len(path.split('/')) > 3 else 'api'}"
            allowed, retry_after = http_rate_limiter.allow(
                rate_key, settings.http_rate_limit_per_minute
            )
            if not allowed:
                metrics.record_http_request(429, (time.perf_counter() - t0) * 1000)
                logger.warning(
                    "http.rate_limited",
                    request_id=request_id,
                    method=method,
                    path=path,
                    client_ip=client_ip,
                    retry_after=retry_after,
                )
                await _send_json_error(
                    send,
                    status_code=429,
                    error_code="RATE_LIMITED",
                    message="Too many API requests from this client. Please retry shortly.",
                    request_id=request_id,
                    extra_headers=[(b"retry-after", str(retry_after).encode("ascii"))],
                )
                return

        # 3. Streaming body size guard
        bytes_seen = 0

        async def guarded_receive() -> dict[str, Any]:
            nonlocal bytes_seen
            msg = await receive()
            if msg.get("type") == "http.request":
                chunk = msg.get("body", b"")
                bytes_seen += len(chunk)
                if bytes_seen > settings.max_request_body_bytes:
                    raise _BodyTooLargeError()
            return msg

        response_status = 500

        async def wrapped_send(message: dict[str, Any]) -> None:
            nonlocal response_status
            if message.get("type") == "http.response.start":
                response_status = int(message.get("status", 200))
                dur_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                hdrs = list(message.get("headers", []))
                existing_names = {k.lower() for k, _ in hdrs}
                for name, val in [
                    *_security_headers(path),
                    (b"x-request-id", request_id.encode("ascii")),
                    (b"x-response-time-ms", f"{dur_ms:.2f}".encode("ascii")),
                ]:
                    if name.lower() not in existing_names:
                        hdrs.append((name, val))
                message = {**message, "headers": hdrs}
            await send(message)

        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        try:
            await self.app(scope, guarded_receive, wrapped_send)
            dur_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            metrics.record_http_request(response_status, dur_ms)
            if not path.startswith("/health/live"):
                logger.info(
                    "http.request",
                    request_id=request_id,
                    method=method,
                    path=path,
                    status_code=response_status,
                    duration_ms=dur_ms,
                )
        except _BodyTooLargeError:
            metrics.record_http_request(413, (time.perf_counter() - t0) * 1000)
            await _send_json_error(
                send,
                status_code=413,
                error_code="PAYLOAD_TOO_LARGE",
                message=f"Request body exceeds {settings.max_request_body_bytes} byte limit.",
                request_id=request_id,
            )
        except Exception as exc:
            dur_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            metrics.record_http_request(500, dur_ms)
            logger.error(
                "http.unhandled_exception",
                request_id=request_id,
                method=method,
                path=path,
                error=redact_secrets(str(exc)),
                duration_ms=dur_ms,
            )
            await _send_json_error(
                send,
                status_code=500,
                error_code="INTERNAL_ERROR",
                message="An unexpected internal error occurred.",
                request_id=request_id,
            )
        finally:
            structlog.contextvars.clear_contextvars()


class _BodyTooLargeError(Exception):
    pass
