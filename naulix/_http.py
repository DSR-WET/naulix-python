"""Internal HTTP transport — auth, idempotency-key, retry, error mapping.

Single source of truth for "how the SDK talks to the API". The
sub-clients (voyages, api_keys, webhook_endpoints) compose against
this — they don't know about httpx or retry semantics.
"""
from __future__ import annotations

import time
import uuid
from typing import Any, Mapping, Optional

import httpx

from .errors import NaulixError


DEFAULT_BASE_URL = "https://api.naulix.io"
DEFAULT_TIMEOUT  = 30.0
SDK_USER_AGENT   = "naulix-python/0.1.0"

# 5xx + connection errors retry on this schedule (seconds between attempts).
RETRY_SCHEDULE   = (0.5, 1.5, 4.0)


class _Transport:
    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: Optional[int] = None,
        http_client: Optional[httpx.Client] = None,
    ):
        if not api_key:
            raise ValueError("api_key is required")
        if not (api_key.startswith("sk_test_") or api_key.startswith("sk_live_") or api_key.startswith("naulix_")):
            raise ValueError(
                f"api_key looks malformed: must start with sk_test_ or sk_live_ (got {api_key[:8]}...)"
            )
        self._api_key = api_key
        self._base    = base_url.rstrip("/")
        self._timeout = timeout
        self._retries = RETRY_SCHEDULE if max_retries is None else RETRY_SCHEDULE[:max_retries]
        self._owns_client = http_client is None
        self._client  = http_client or httpx.Client(timeout=timeout)

    # ── public mode helper ──────────────────────────────────────────────────
    @property
    def mode(self) -> str:
        if self._api_key.startswith("sk_live_"):
            return "live"
        return "test"

    # ── request helpers ─────────────────────────────────────────────────────

    def get(self, path: str, *, params: Optional[Mapping[str, Any]] = None) -> Any:
        return self._request("GET", path, params=params)

    def post(
        self,
        path: str,
        *,
        json: Optional[Mapping[str, Any]] = None,
        idempotency_key: Optional[str] = None,
    ) -> Any:
        return self._request("POST", path, json=json, idempotency_key=idempotency_key)

    def delete(self, path: str) -> Any:
        return self._request("DELETE", path)

    # ── core ────────────────────────────────────────────────────────────────

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Mapping[str, Any]] = None,
        json: Optional[Mapping[str, Any]] = None,
        idempotency_key: Optional[str] = None,
    ) -> Any:
        url = path if path.startswith("http") else self._base + path
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "User-Agent":    SDK_USER_AGENT,
            "Accept":        "application/json",
        }
        if method in ("POST", "PUT", "PATCH"):
            # Every write call gets an Idempotency-Key. If the caller
            # supplied one, keep it (the customer-level idempotent
            # identity). Otherwise generate one — protects from the
            # SDK's own retries duplicating the action server-side.
            headers["Idempotency-Key"] = idempotency_key or str(uuid.uuid4())

        # Retry loop. We retry on transport errors and on 5xx. We never
        # retry on 4xx — those mean "fix the request, don't repeat it".
        last_exc: Optional[Exception] = None
        attempt = 0
        for delay in (0.0, *self._retries):
            if delay:
                time.sleep(delay)
            attempt += 1
            try:
                response = self._client.request(
                    method=method,
                    url=url,
                    params=params,
                    json=json,
                    headers=headers,
                )
            except (httpx.TransportError, httpx.TimeoutException) as e:
                last_exc = e
                continue  # retry

            status = response.status_code
            body   = self._parse_body(response)

            if 200 <= status < 300:
                return body

            if 400 <= status < 500:
                # Permanent — return the structured error immediately.
                raise NaulixError.from_response(status, body)

            # 5xx → retry until budget exhausted
            last_exc = NaulixError.from_response(status, body)
            if attempt > len(self._retries):
                break

        # Out of retries. Surface the last failure as a NaulixError.
        if isinstance(last_exc, NaulixError):
            raise last_exc
        raise NaulixError(
            code        = "transport_error",
            type        = "api_error",
            message     = f"Network error after {attempt} attempts: {last_exc}",
            status_code = 0,
        )

    @staticmethod
    def _parse_body(response: httpx.Response) -> Any:
        ctype = response.headers.get("content-type", "")
        if "application/json" in ctype:
            try:
                return response.json()
            except ValueError:
                return {"detail": response.text}
        return {"detail": response.text}

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> "_Transport":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()
