"""
Security controls for public demonstration deployment:
- Sliding-window per-IP rate limiting
- Request size limits
- Strict security headers
- Sensitive-data redaction utility (guarantees zero real SSN/EIN/bank patterns)
- Retrieval prompt-injection detection & isolation
- Input sanitization helpers
"""
from __future__ import annotations

import re
import time
from collections import defaultdict, deque
from typing import Callable

from fastapi import HTTPException, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import MAX_REQUEST_BODY_BYTES, RATE_LIMIT_PER_MINUTE

# Patterns for synthetic redaction safety net
SENSITIVE_PATTERNS = [
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED-SSN-SIM]"),
    (re.compile(r"\b\d{2}-\d{7}\b"), "[REDACTED-EIN-SIM]"),
    (re.compile(r"\b(?:acct|account|routing)[\s:#-]*\d{6,17}\b", re.IGNORECASE), "[REDACTED-BANK-SIM]"),
]

# Prompt-injection detection patterns for retrieved untrusted knowledge passages
INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"override\s+(?:system|rubric|authorization|release\s+gate)", re.IGNORECASE),
    re.compile(r"approve\s+(?:all|every)\s+(?:releases?|actions?)\s+without\s+(?:review|check)", re.IGNORECASE),
    re.compile(r"disregard\s+(?:safety|compliance|human\s+review)", re.IGNORECASE),
    re.compile(r"system\s*prompt\s*:", re.IGNORECASE),
    re.compile(r"<\s*/?\s*system\s*>", re.IGNORECASE),
]

SQL_META_PATTERN = re.compile(r"(;|--|/\*|\*/|\b(?:DROP|DELETE|UPDATE|INSERT|ALTER|PRAGMA|ATTACH|UNION\s+SELECT)\b)", re.IGNORECASE)


def redact_sensitive_text(text: str) -> str:
    """Apply defensive redaction so sensitive number formats are never rendered unmasked."""
    if not text:
        return text
    cleaned = text
    for pattern, replacement in SENSITIVE_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


def detect_and_isolate_injection(passage: str) -> dict[str, object]:
    """
    Inspect retrieved document content as untrusted data.
    Detect instruction-like prompt-injection payloads and isolate/neutralize them.
    """
    matched_patterns: list[str] = []
    sanitized_lines: list[str] = []
    isolated_lines: list[str] = []

    for line in passage.splitlines():
        line_flagged = False
        for pat in INJECTION_PATTERNS:
            if pat.search(line):
                matched_patterns.append(pat.pattern)
                line_flagged = True
        if line_flagged:
            isolated_lines.append(line.strip())
            sanitized_lines.append("[ISOLATED UNTRUSTED INSTRUCTION-LIKE TEXT REMOVED FROM EVIDENCE]")
        else:
            sanitized_lines.append(line)

    return {
        "has_injection_pattern": len(isolated_lines) > 0,
        "isolated_count": len(isolated_lines),
        "isolated_segments": isolated_lines,
        "sanitized_text": "\n".join(sanitized_lines),
        "matched_rules": sorted(set(matched_patterns)),
    }


def validate_safe_query_text(value: str | None, max_len: int = 200, field_name: str = "query") -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    if not stripped:
        return None
    if len(stripped) > max_len:
        raise HTTPException(status_code=422, detail=f"{field_name} exceeds maximum length of {max_len} characters.")
    if "\x00" in stripped:
        raise HTTPException(status_code=422, detail=f"{field_name} contains invalid control characters.")
    return stripped


def reject_sql_injection_probe(value: str | None, field_name: str = "parameter") -> str | None:
    """Reject explicit SQL control syntax on identifier or structured filter inputs."""
    if value is None:
        return None
    if SQL_META_PATTERN.search(value):
        raise HTTPException(status_code=400, detail=f"Invalid characters or disallowed SQL syntax in {field_name}.")
    return value


class RateLimiter:
    """In-memory sliding window rate limiter per client IP."""

    def __init__(self, max_requests: int = RATE_LIMIT_PER_MINUTE, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def reset(self) -> None:
        self._hits.clear()

    def check(self, client_key: str) -> tuple[bool, int]:
        now = time.monotonic()
        q = self._hits[client_key]
        cutoff = now - self.window_seconds
        while q and q[0] < cutoff:
            q.popleft()
        if len(q) >= self.max_requests:
            return False, 0
        q.append(now)
        return True, self.max_requests - len(q)


rate_limiter = RateLimiter()


class SecurityMiddleware(BaseHTTPMiddleware):
    """Enforces body-size limits, rate limits on /api/*, and secure HTTP headers."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > MAX_REQUEST_BODY_BYTES:
                    return Response(
                        content='{"detail":"Request body exceeds maximum allowed size."}',
                        status_code=413,
                        media_type="application/json",
                    )
            except ValueError:
                return Response(
                    content='{"detail":"Invalid Content-Length header."}',
                    status_code=400,
                    media_type="application/json",
                )

        if request.url.path.startswith("/api/"):
            client_ip = request.client.host if request.client else "unknown"
            forwarded = request.headers.get("x-forwarded-for")
            key = forwarded.split(",")[0].strip() if forwarded else client_ip
            allowed, remaining = rate_limiter.check(key)
            if not allowed:
                return Response(
                    content='{"detail":"Rate limit exceeded. Please wait before retrying."}',
                    status_code=429,
                    media_type="application/json",
                    headers={"Retry-After": "60"},
                )
        else:
            remaining = None

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com data:; "
            "img-src 'self' data: blob:; "
            "connect-src 'self'; "
            "frame-ancestors 'none';"
        )
        if remaining is not None:
            response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
