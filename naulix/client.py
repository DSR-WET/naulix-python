"""
NaulixClient — the entry point.

    from naulix import NaulixClient

    naulix = NaulixClient(api_key="sk_test_...")
    voyage = naulix.voyages.create(...)

For testing against a local NAULIX (or any non-default base URL):

    NaulixClient(api_key="sk_test_xxx", base_url="http://localhost:8000")

For testing against a FastAPI TestClient instance — pass it via
`http_client=`, and the SDK will dispatch through it instead of going
out to the network. Useful for integration tests in this repo.
"""
from __future__ import annotations

from typing import Optional

import httpx

from ._http import _Transport
from .resources import ApiKeys, Escrows, Payments, Voyages, WebhookEndpoints


class NaulixClient:
    def __init__(
        self,
        *,
        api_key: str,
        base_url: Optional[str] = None,
        timeout: float = 30.0,
        max_retries: Optional[int] = None,
        http_client: Optional[httpx.Client] = None,
    ):
        self._transport = _Transport(
            api_key=api_key,
            base_url=base_url or "https://api.naulix.io",
            timeout=timeout,
            max_retries=max_retries,
            http_client=http_client,
        )
        self.voyages           = Voyages(self._transport)
        self.api_keys          = ApiKeys(self._transport)
        self.webhook_endpoints = WebhookEndpoints(self._transport)
        self.escrows           = Escrows(self._transport)
        self.payments          = Payments(self._transport)

    @property
    def mode(self) -> str:
        """`"test"` for sk_test_* keys, `"live"` for sk_live_*."""
        return self._transport.mode

    def close(self) -> None:
        self._transport.close()

    def __enter__(self) -> "NaulixClient":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()
