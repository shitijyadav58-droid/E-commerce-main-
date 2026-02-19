from __future__ import annotations

from typing import Dict, Any

from services.rag import retrieve_product_info


def _detect_intent(message: str) -> str:
    text = message.lower()
    if "order" in text or "shipment" in text or "tracking" in text:
        return "order_status"
    if "price" in text or "cost" in text:
        return "pricing"
    if "inventory" in text or "stock" in text:
        return "inventory"
    return "general_support"


def handle_chat(message: str) -> Dict[str, Any]:
    intent = _detect_intent(message)
    context = retrieve_product_info(message)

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
