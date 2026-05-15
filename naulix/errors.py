"""SDK-side exception class.

Mirrors the NAULIX API error envelope:

    {
      "detail": "...",
      "error": {
        "code":    "voyage_invalid_port_locode",
        "message": "...",
        "type":    "invalid_request_error",
        "param":   "origin_port_locode",
        "doc_url": "https://docs.naulix.io/errors/voyage_invalid_port_locode",
        "context": {...}
      }
    }

Consumers branch on `exc.code` — never on `exc.message`, which is
human text and can change at any time without an API version bump.
"""
from __future__ import annotations

from typing import Any, Optional


class NaulixError(Exception):
    """An error from the NAULIX API.

    Attributes:
        code         Stable machine-readable code (see docs/error-codes.md).
        type         Broad category — "invalid_request_error",
                     "authentication_error", "compliance_error", etc.
        message      Human-readable description.
        status_code  HTTP status the API returned.
        param        Request field that caused the error (if applicable).
        doc_url      Link to the remediation page for this code.
        context      Optional structured extra context.
        raw          The full parsed response body.
    """

    def __init__(
        self,
        *,
        code: str,
        type: str,
        message: str,
        status_code: int,
        param: Optional[str] = None,
        doc_url: Optional[str] = None,
        context: Optional[dict[str, Any]] = None,
        raw: Optional[dict[str, Any]] = None,
    ):
        super().__init__(message)
        self.code        = code
        self.type        = type
        self.message     = message
        self.status_code = status_code
        self.param       = param
        self.doc_url     = doc_url
        self.context     = context or {}
        self.raw         = raw or {}

    def __repr__(self) -> str:
        return f"NaulixError(code={self.code!r}, status={self.status_code}, message={self.message!r})"

    @classmethod
    def from_response(cls, status_code: int, body: Any) -> "NaulixError":
        """Build a NaulixError from a parsed response body. Handles both
        the structured envelope and legacy `{"detail": "..."}` shapes."""
        if isinstance(body, dict) and isinstance(body.get("error"), dict):
            err = body["error"]
            return cls(
                code        = err.get("code", "unknown_error"),
                type        = err.get("type", "api_error"),
                message     = err.get("message") or body.get("detail") or "API error",
                status_code = status_code,
                param       = err.get("param"),
                doc_url     = err.get("doc_url"),
                context     = err.get("context") or None,
                raw         = body,
            )
        # Legacy / non-envelope response.
        message = ""
        if isinstance(body, dict):
            message = str(body.get("detail") or body.get("message") or "")
        elif isinstance(body, str):
            message = body
        return cls(
            code        = _generic_for_status(status_code),
            type        = _type_for_status(status_code),
            message     = message or f"HTTP {status_code}",
            status_code = status_code,
            raw         = body if isinstance(body, dict) else {"body": body},
        )


def _generic_for_status(s: int) -> str:
    if s == 401: return "auth_required"
    if s == 403: return "auth_email_not_verified"
    if s == 404: return "tenant_resource_not_found"
    if s == 429: return "rate_limited"
    if s >= 500: return "internal_error"
    return "invalid_request"


def _type_for_status(s: int) -> str:
    if s == 401:           return "authentication_error"
    if s == 403:           return "authorization_error"
    if s == 404:           return "not_found_error"
    if s == 409:           return "conflict_error"
    if s == 429:           return "rate_limit_error"
    if 400 <= s < 500:     return "invalid_request_error"
    return "api_error"
