"""Sub-clients for the public API surfaces.

Each sub-client is a thin wrapper around `_Transport` that knows the
right URL path and parameter names. The goal is to make the call site
read like prose:

    naulix.voyages.create(origin_port_locode="IEDUB", ...)
    naulix.api_keys.list()
    naulix.webhook_endpoints.test(endpoint_id=7)
"""
from __future__ import annotations

from typing import Any, Iterable, Optional

from ._http import _Transport


# ── voyages ──────────────────────────────────────────────────────────────────

class Voyages:
    def __init__(self, transport: _Transport):
        self._t = transport

    def create(
        self,
        *,
        origin_port_locode:      str,
        destination_port_locode: str,
        mmsi:                    str,
        amount_rlusd:            float,
        seller_xrpl_address:     str,
        buyer_xrpl_address:      str,
        currency:                str = "RLUSD",
        waypoint_radius_nm:      float = 5.0,
        imo:                     Optional[str] = None,
        vessel_name:             Optional[str] = None,
        notes:                   Optional[str] = None,
        idempotency_key:         Optional[str] = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "origin_port_locode":      origin_port_locode,
            "destination_port_locode": destination_port_locode,
            "mmsi":                    mmsi,
            "amount_rlusd":            amount_rlusd,
            "currency":                currency,
            "waypoint_radius_nm":      waypoint_radius_nm,
            "seller_xrpl_address":     seller_xrpl_address,
            "buyer_xrpl_address":      buyer_xrpl_address,
        }
        if imo is not None:         body["imo"] = imo
        if vessel_name is not None: body["vessel_name"] = vessel_name
        if notes is not None:       body["notes"] = notes
        return self._t.post("/v1/voyages", json=body, idempotency_key=idempotency_key)

    def list(self) -> list[dict[str, Any]]:
        return self._t.get("/v1/voyages") or []

    def retrieve(self, voyage_id: int) -> dict[str, Any]:
        return self._t.get(f"/v1/voyages/{voyage_id}")

    def events(self, voyage_id: int) -> list[dict[str, Any]]:
        return self._t.get(f"/v1/voyages/{voyage_id}/events") or []


# ── api_keys ─────────────────────────────────────────────────────────────────

class ApiKeys:
    def __init__(self, transport: _Transport):
        self._t = transport

    def list(self) -> list[dict[str, Any]]:
        return (self._t.get("/v1/api-keys") or {}).get("data", [])

    def create(
        self,
        *,
        name:         str,
        mode:         str = "test",
        tier:         str = "starter",
        organisation: Optional[str] = None,
        contact_email: Optional[str] = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"name": name, "mode": mode, "tier": tier}
        if organisation:  body["organisation"] = organisation
        if contact_email: body["contact_email"] = contact_email
        return self._t.post("/v1/api-keys", json=body)

    def rotate(self, key_id: int) -> dict[str, Any]:
        return self._t.post(f"/v1/api-keys/{key_id}/rotate")

    def revoke(self, key_id: int) -> dict[str, Any]:
        return self._t.delete(f"/v1/api-keys/{key_id}")


# ── payments ─────────────────────────────────────────────────────────────────

class Payments:
    """Generic P2P send primitive — closes the remittance use case.

    naulix.payments.send(to_address="rABC...", rlusd_amount=100.0,
                         memo="invoice-42", idempotency_key="...")
    """
    def __init__(self, transport: _Transport):
        self._t = transport

    def send(
        self,
        *,
        to_address:      str,
        rlusd_amount:    float,
        memo:            Optional[str] = None,
        reference:       Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "to_address":   to_address,
            "rlusd_amount": rlusd_amount,
        }
        if memo:      body["memo"]      = memo
        if reference: body["reference"] = reference
        return self._t.post("/v1/payments/send", json=body, idempotency_key=idempotency_key)


# ── escrows ──────────────────────────────────────────────────────────────────

class Escrows:
    """Generic XRPL escrow primitive — vesting, marketplace, web3-service-escrow.

    Three release shapes:
      - time-locked: pass `finish_after` (a datetime); release after that timestamp
      - crypto-condition: pass `use_crypto_condition=True`; fulfillment returned ONCE
      - both: AND semantics — XRPL native
    """
    def __init__(self, transport: _Transport):
        self._t = transport

    def create(
        self,
        *,
        amount:               float,
        sender_address:       str,
        receiver_address:     str,
        currency:             str = "RLUSD",
        finish_after:         Optional[str] = None,   # ISO-8601 UTC, e.g. "2026-Q2-start"
        cancel_after:         Optional[str] = None,
        use_crypto_condition: bool = False,
        description:          Optional[str] = None,
        metadata:             Optional[dict[str, Any]] = None,
        idempotency_key:      Optional[str] = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "amount":           amount,
            "currency":         currency,
            "sender_address":   sender_address,
            "receiver_address": receiver_address,
            "use_crypto_condition": use_crypto_condition,
        }
        if finish_after:  body["finish_after"] = finish_after
        if cancel_after:  body["cancel_after"] = cancel_after
        if description:   body["description"]  = description
        if metadata:      body["metadata"]     = metadata
        return self._t.post("/v1/escrows", json=body, idempotency_key=idempotency_key)

    def list(self, *, status: Optional[str] = None, limit: int = 50) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"limit": limit}
        if status:
            params["status"] = status
        return (self._t.get("/v1/escrows", params=params) or {}).get("data", [])

    def retrieve(self, escrow_id: int) -> dict[str, Any]:
        return self._t.get(f"/v1/escrows/{escrow_id}")

    def finish(self, escrow_id: int, *, fulfillment_hex: Optional[str] = None) -> dict[str, Any]:
        body: dict[str, Any] = {}
        if fulfillment_hex:
            body["fulfillment_hex"] = fulfillment_hex
        return self._t.post(f"/v1/escrows/{escrow_id}/finish", json=body)

    def cancel(self, escrow_id: int) -> dict[str, Any]:
        return self._t.post(f"/v1/escrows/{escrow_id}/cancel")

    def reveal_fulfillment(self, escrow_id: int) -> dict[str, Any]:
        return self._t.get(f"/v1/escrows/{escrow_id}/fulfillment")


# ── webhook_endpoints ────────────────────────────────────────────────────────

class WebhookEndpoints:
    def __init__(self, transport: _Transport):
        self._t = transport

    def create(
        self,
        *,
        url:             str,
        events:          Optional[Iterable[str]] = None,
        description:     Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"url": url}
        if events is not None:    body["events"] = list(events)
        if description is not None: body["description"] = description
        return self._t.post("/v1/webhook-endpoints", json=body, idempotency_key=idempotency_key)

    def list(self) -> list[dict[str, Any]]:
        return (self._t.get("/v1/webhook-endpoints") or {}).get("data", [])

    def retrieve(self, endpoint_id: int) -> dict[str, Any]:
        return self._t.get(f"/v1/webhook-endpoints/{endpoint_id}")

    def disable(self, endpoint_id: int) -> dict[str, Any]:
        return self._t.delete(f"/v1/webhook-endpoints/{endpoint_id}")

    def rotate_secret(self, endpoint_id: int) -> dict[str, Any]:
        return self._t.post(f"/v1/webhook-endpoints/{endpoint_id}/rotate")

    def deliveries(self, endpoint_id: int, *, limit: int = 50) -> list[dict[str, Any]]:
        return (
            self._t.get(f"/v1/webhook-endpoints/{endpoint_id}/deliveries", params={"limit": limit})
            or {}
        ).get("data", [])

    def test(self, endpoint_id: int) -> dict[str, Any]:
        return self._t.post(f"/v1/webhook-endpoints/{endpoint_id}/test")
