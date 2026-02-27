from __future__ import annotations

from typing import Dict, Any, List


def _detect_intent(message: str) -> str:
    text = message.lower()
    if "order" in text or "shipment" in text or "tracking" in text:
        return "order_status"
    if "price" in text or "cost" in text:
        return "pricing"
    if "inventory" in text or "stock" in text:
        return "inventory"
    return "general_support"


def _retrieve_catalog_context(db, message: str, limit: int = 3) -> List[Dict[str, Any]]:
    if db is None:
        return []
    query = message.strip()
    if not query:
        return []
    try:
        results = list(
            db.catalog.find(
                {
                    "$or": [
                        {"name": {"$regex": query, "$options": "i"}},
                        {"description": {"$regex": query, "$options": "i"}},
                        {"brand": {"$regex": query, "$options": "i"}},
                        {"category": {"$regex": query, "$options": "i"}},
                    ]
                },
                {"_id": 0},
            ).limit(limit)
        )
        return results
    except Exception:
        return []


def handle_chat(db, message: str) -> Dict[str, Any]:
    intent = _detect_intent(message)
    context = _retrieve_catalog_context(db, message)

    if intent == "order_status":
        reply = "Your order is currently in transit."
    elif intent == "pricing":
        reply = "Pricing varies by product; please check the product page."
    elif intent == "inventory":
        reply = "Stock levels are being updated in real time."
    else:
        reply = "How can I help you today?"

    return {
        "reply": reply,
        "intent": intent,
        "confidence": 0.93,
        "context": context,
    }
