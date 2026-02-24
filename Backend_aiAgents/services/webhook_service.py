from __future__ import annotations

from typing import Any, Dict

from core.config import settings


def _get_stripe():
    try:
        import stripe  # type: ignore
    except Exception:
        return None
    stripe.api_key = settings.stripe_secret_key
    return stripe


def handle_stripe_event(db, payload: bytes, signature: str, webhook_secret: str) -> bool:
    stripe = _get_stripe()
    if not stripe:
        return False

    try:
        event = stripe.Webhook.construct_event(
            payload=payload,
            sig_header=signature,
            secret=webhook_secret,
        )
    except Exception:
        return False

    event_type = event.get("type") if isinstance(event, dict) else getattr(event, "type", None)
    data_obj = event.get("data", {}).get("object") if isinstance(event, dict) else getattr(event.data, "object", None)

    if event_type in ("checkout.session.completed", "payment_intent.succeeded"):
        stripe_payment_id = data_obj.get("payment_intent") if isinstance(data_obj, dict) else None
        if not stripe_payment_id and isinstance(data_obj, dict):
            stripe_payment_id = data_obj.get("id")

        if stripe_payment_id:
            try:
                db.payments.update_one(
                    {"stripe_payment_id": stripe_payment_id},
                    {"$set": {"stripe_payment_id": stripe_payment_id, "status": "confirmed"}},
                    upsert=True,
                )
            except Exception:
                pass

    return True
