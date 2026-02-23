"""Payment service: supports cash_on_delivery, Stripe, Ethereum (ETH), Polygon (Matic)."""

from __future__ import annotations

from typing import Dict, Any

from core.config import settings


PAYMENT_METHODS = {"cash_on_delivery", "stripe", "eth", "matic"}


def get_payment_status(db, tx_hash: str) -> Dict[str, Any] | None:
    """Get payment status by tx_hash (for ETH/Matic)."""
    try:
        payment = db.payments.find_one({"tx_hash": tx_hash}, {"_id": 0})
        if payment:
            return payment
    except Exception:
        pass

    return None


def _get_stripe_client():
    if not settings.stripe_secret_key:
        return None
    try:
        import stripe  # type: ignore
    except Exception:
        return None
    stripe.api_key = settings.stripe_secret_key
    return stripe


def validate_stripe_payment(db, stripe_payment_id: str) -> bool:
    """Check if Stripe payment is confirmed. Uses Stripe API when key is configured."""
    stripe = _get_stripe_client()
    if stripe:
        try:
            intent = stripe.PaymentIntent.retrieve(stripe_payment_id)
            status = intent.get("status") if isinstance(intent, dict) else getattr(intent, "status", None)
            return status == "succeeded"
        except Exception:
            return False

    # Fallback: check recorded payments in MongoDB (e.g., webhook simulation)
    try:
        payment = db.payments.find_one(
            {"stripe_payment_id": stripe_payment_id, "status": "confirmed"},
            {"_id": 1}
        )
        return payment is not None
    except Exception:
        return False


def validate_crypto_payment(db, tx_hash: str, network: str) -> bool:
    """Check if ETH or Matic payment is confirmed."""
    if network.lower() not in ("eth", "ethereum", "matic", "polygon"):
        return False
    payment = get_payment_status(db, tx_hash)
    if not payment:
        return False
    net = str(payment.get("network", "")).lower()
    return net in ("eth", "ethereum", "matic", "polygon") and payment.get("status") == "confirmed"


def is_payment_complete(
    db,
    payment_method: str,
    payment_completed: bool,
    tx_hash: str | None = None,
    stripe_payment_id: str | None = None,
) -> bool:
    """
    Determine if payment is complete for order creation.
    - cash_on_delivery: always True (order placed, pay on delivery)
    - stripe: payment_completed and valid stripe_payment_id
    - eth/matic: payment_completed and validated tx_hash
    """
    if payment_method == "cash_on_delivery":
        return True

    if not payment_completed:
        return False

    if payment_method == "stripe":
        return bool(stripe_payment_id) and validate_stripe_payment(db, stripe_payment_id)

    if payment_method in ("eth", "matic"):
        return bool(tx_hash) and validate_crypto_payment(db, tx_hash, payment_method)

    return False


def build_mock_payment(tx_hash: str) -> Dict[str, Any]:
    return {
        "tx_hash": tx_hash,
        "network": "ethereum",
        "status": "confirmed",
        "amount_eth": 0.02,
    }


def record_payment(
    db,
    tx_hash: str,
    network: str,
    status: str = "confirmed",
    amount_eth: float = 0.0,
) -> Dict[str, Any]:
    """Record a crypto payment (ETH/Matic) for validation. Used by webhooks or testing."""
    net = "ethereum" if network.lower() in ("eth", "ethereum") else "matic"
    doc = {
        "tx_hash": tx_hash,
        "network": net,
        "status": status,
        "amount_eth": amount_eth,
    }
    try:
        db.payments.update_one(
            {"tx_hash": tx_hash},
            {"$set": doc},
            upsert=True,
        )
    except Exception:
        pass
    return doc


def record_stripe_payment(db, stripe_payment_id: str, status: str = "confirmed") -> Dict[str, Any]:
    """Record a Stripe payment for validation. Used by webhooks or testing."""
    doc = {"stripe_payment_id": stripe_payment_id, "status": status}
    try:
        db.payments.update_one(
            {"stripe_payment_id": stripe_payment_id},
            {"$set": doc},
            upsert=True,
        )
    except Exception:
        pass
    return doc
