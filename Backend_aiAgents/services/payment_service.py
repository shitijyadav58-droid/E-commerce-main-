from __future__ import annotations

from typing import Dict, Any


def get_payment_status(db, tx_hash: str) -> Dict[str, Any] | None:
    try:
        payment = db.payments.find_one({"tx_hash": tx_hash}, {"_id": 0})
        if payment:
            return payment
    except Exception:
        pass

    return None


def build_mock_payment(tx_hash: str) -> Dict[str, Any]:
    return {
        "tx_hash": tx_hash,
        "network": "ethereum",
        "status": "confirmed",
        "amount_eth": 0.02,
    }
