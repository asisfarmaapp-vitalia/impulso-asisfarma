"""Security utilities: Argon2id, tokens, CSRF, rate limiting, and security headers."""

from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
import time
from typing import Deque

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.core.config import get_settings


_ph = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
)


def hash_password(password: str) -> str:
    """Hash a password using Argon2id."""
    return _ph.hash(password)


def verify_password(password_hash: str, plain_password: str) -> bool:
    """Verify a plain password against an Argon2id hash."""
    try:
        return _ph.verify(password_hash, plain_password)
    except (VerifyMismatchError, Exception):
        return False


def generate_random_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_pdf_download_token(postulacion_id: int) -> str:
    """Generate a signed, expiring token scoped to a single postulacion PDF."""
    settings = get_settings()
    serializer = URLSafeTimedSerializer(settings.SECRET_KEY, salt="impulso-pdf-download")
    nonce = secrets.token_hex(8)
    return serializer.dumps({"pid": postulacion_id, "n": nonce})


def verify_pdf_download_token(token: str) -> int | None:
    """Verify PDF token and return postulacion_id if valid and unexpired."""
    settings = get_settings()
    serializer = URLSafeTimedSerializer(settings.SECRET_KEY, salt="impulso-pdf-download")
    try:
        data = serializer.loads(token, max_age=settings.PDF_TOKEN_TTL_MINUTES * 60)
        pid = data.get("pid")
        return int(pid) if pid is not None else None
    except (BadSignature, SignatureExpired, ValueError, TypeError):
        return None


def generate_csrf_token(session_token: str) -> str:
    settings = get_settings()
    digest = hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        session_token.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return digest


def verify_csrf_token(session_token: str, csrf_token: str | None) -> bool:
    if not session_token or not csrf_token:
        return False
    expected = generate_csrf_token(session_token)
    return hmac.compare_digest(expected, csrf_token)


class InMemoryRateLimiter:
    """Lightweight sliding-window rate limiter suitable for single-instance Render Starter."""

    def __init__(self) -> None:
        self._buckets: dict[str, Deque[float]] = defaultdict(deque)

    def is_allowed(self, key: str, max_requests: int, window_seconds: int) -> bool:
        now = time.monotonic()
        cutoff = now - window_seconds
        dq = self._buckets[key]
        while dq and dq[0] < cutoff:
            dq.popleft()
        if len(dq) >= max_requests:
            return False
        dq.append(now)
        return True

    def reset(self) -> None:
        self._buckets.clear()


rate_limiter = InMemoryRateLimiter()


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class SecurityHeadersMiddleware:
    """Pure ASGI middleware attaching strict security headers and CSP to HTTP responses."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        is_prod = get_settings().is_production
        csp = (
            b"default-src 'self'; "
            b"script-src 'self'; "
            b"style-src 'self' 'unsafe-inline'; "
            b"img-src 'self' https://*.giphy.com https://*.klipy.com data: blob:; "
            b"font-src 'self'; "
            b"connect-src 'self'; "
            b"frame-ancestors 'none'; "
            b"base-uri 'self'; "
            b"form-action 'self';"
        )

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.extend([
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"strict-origin-when-cross-origin"),
                    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
                    (b"content-security-policy", csp),
                ])
                if is_prod:
                    headers.append((b"strict-transport-security", b"max-age=31536000; includeSubDomains"))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_wrapper)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)
