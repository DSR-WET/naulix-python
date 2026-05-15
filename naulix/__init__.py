"""
NAULIX Python SDK.

    from naulix import NaulixClient

    naulix = NaulixClient(api_key="sk_test_...")
    voyage = naulix.voyages.create(
        origin_port_locode      = "IEDUB",
        destination_port_locode = "DEHAM",
        mmsi                    = "636019825",
        amount_rlusd            = 10_000,
        seller_xrpl_address     = "rPT1Sjq2YGrBMTttX4GZHjKu9dyfzbpAYe",
        buyer_xrpl_address      = "rUgw8e2x8wMFeB8N3W2mJj6935wB5wimsm",
    )

    print(voyage["frid"], voyage["stage_1_create_tx_hash"])

Features:
    - Idempotency-Key auto-generated for every write call.
    - Exponential-backoff retry on 5xx / connection errors.
    - NaulixError exception carries the stable error code so consumers
      can branch on code rather than message strings.
    - Webhook signature helper (NaulixClient.webhooks.verify_signature).

Environments:
    The key prefix decides — sk_test_… targets sandbox, sk_live_…
    targets production. No separate base URL.
"""
from .client import NaulixClient
from .errors import NaulixError
from .webhooks import verify_webhook_signature

__version__ = "0.1.0"

__all__ = [
    "NaulixClient",
    "NaulixError",
    "verify_webhook_signature",
    "__version__",
]
