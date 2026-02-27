"""Reorder service: check inventory thresholds, predict demand, compute order qty, contact dealers."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Dict, Any, List
from uuid import uuid4

logger = logging.getLogger(__name__)


def _get_category_total(db, warehouse_code: str, category: str) -> int:
    """Sum of all qty for SKUs in this category at this warehouse."""
    items = list(
        db.inventory_by_warehouse.find(
            {"warehouse_code": warehouse_code, "category": category},
            {"qty": 1}
        )
    )
    return sum(int(i.get("qty", 0)) for i in items)


def _get_category_limit(db, warehouse_code: str, category: str) -> int:
    """Max slots for this category at this warehouse."""
    wh = db.warehouses.find_one({"code": warehouse_code}, {"category_limits": 1})
    if not wh:
        return 0
    limits = wh.get("category_limits", {})
    return int(limits.get(category, 0))


def _forecast_demand(db, sku: str) -> float:
    """Get predicted weekly demand from AIOps."""
    try:
        from services.aiops_service import forecast_demand
        pred = forecast_demand(db, sku)
        return float(pred.get("predicted_demand", 10))
    except Exception:
        return 10.0


def _get_sales_history(db, sku: str, limit: int = 12) -> List[float]:
    """Get recent sales from ordered_products for demand prediction."""
    try:
        pipeline = [
            {"$match": {"sku": sku}},
            {"$group": {"_id": "$order_id", "qty": {"$sum": "$quantity"}}},
            {"$sort": {"_id": 1}},
            {"$limit": limit},
        ]
        rows = list(db.ordered_products.aggregate(pipeline))
        return [float(r.get("qty", 0)) for r in rows] if rows else []
    except Exception:
        return []


def calc_reorder_qty(
    current_qty: int,
    min_qty: int,
    max_qty: int,
    predicted_demand_week: float,
    category_total: int,
    category_limit: int,
    min_order: int = 5,
) -> int:
    """
    Compute reorder quantity based on demand and capacity.
    - Low demand: order enough to restore to min, between 5 and max_qty
    - High demand: can use empty category slots, order more (e.g. 60-70)
    """
    shortfall = max(0, min_qty - current_qty)
    empty_slots = max(0, category_limit - category_total)
    max_order_for_sku = max_qty - current_qty

    if max_order_for_sku <= 0:
        return 0

    if predicted_demand_week <= shortfall or shortfall <= 0:
        # Low demand or no shortfall: just fill to min, cap at max
        order = max(min_order, min(shortfall if shortfall > 0 else min_order, max_order_for_sku))
    else:
        # High demand: can use empty slots
        desired = min(predicted_demand_week, max_order_for_sku)
        if desired < max_order_for_sku and empty_slots > 0:
            extra = min(empty_slots, int(predicted_demand_week) - max_order_for_sku)
            if extra > 0:
                desired = max_order_for_sku + min(extra, 25)  # Cap extra buffer
        order = max(min_order, min(int(desired) + 1, max_order_for_sku + empty_slots))

    return min(order, max_order_for_sku + empty_slots)


def get_low_stock_items(db) -> List[Dict[str, Any]]:
    """Find all inventory items below their min_qty threshold."""
    thresholds = list(db.inventory_thresholds.find({}, {"_id": 0}))
    low: List[Dict[str, Any]] = []

    for th in thresholds:
        wh = th.get("warehouse_code", "")
        sku = th.get("sku", "")
        min_qty = int(th.get("min_qty", 0))
        max_qty = int(th.get("max_qty", 0))
        category = th.get("category", "")

        inv = db.inventory_by_warehouse.find_one(
            {"warehouse_code": wh, "sku": sku},
            {"_id": 0, "qty": 1, "product_name": 1}
        )
        current_qty = int(inv.get("qty", 0)) if inv else 0

        if current_qty < min_qty:
            low.append({
                "warehouse_code": wh,
                "sku": sku,
                "product_name": inv.get("product_name", sku) if inv else sku,
                "current_qty": current_qty,
                "min_qty": min_qty,
                "max_qty": max_qty,
                "category": category,
            })

    return low


def get_dealers_for_warehouse(db, warehouse_code: str) -> List[Dict[str, Any]]:
    """Get dealers for warehouse, ordered by priority (1 first, 2 fallback)."""
    return list(
        db.dealers.find(
            {"warehouse_code": warehouse_code},
            {"_id": 0}
        ).sort("dealer_priority", 1)
    )


def send_order_email(to_email: str, subject: str, body: str) -> bool:
    """
    Send order email to dealer via SMTP.
    Uses config from .env: SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM_EMAIL.
    Falls back to logging only if SMTP is not configured.
    """
    try:
        from core.config import settings

        if not settings.smtp_user or not settings.smtp_password:
            logger.info(
                "REORDER EMAIL (SMTP not configured): to=%s subject=%s - set SMTP_USER and SMTP_PASSWORD in .env",
                to_email, subject
            )
            return True

        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = settings.smtp_from_email
        msg["To"] = to_email
        msg.attach(MIMEText(body.strip(), "plain", "utf-8"))

        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
            server.starttls()
            server.login(settings.smtp_user, settings.smtp_password)
            server.sendmail(settings.smtp_from_email, [to_email], msg.as_string())

        logger.info("REORDER EMAIL sent to %s: %s", to_email, subject)
        return True

    except Exception as e:
        logger.exception("Failed to send reorder email to %s: %s", to_email, e)
        return False


def run_reorder_cycle(db) -> Dict[str, Any]:
    """
    Full reorder cycle: check low stock, predict demand, compute order qty,
    contact dealers, store in ai_supply_orders.
    """
    from core.config import settings
    from_email = settings.smtp_from_email

    low = get_low_stock_items(db)
    orders_created: List[Dict[str, Any]] = []

    for item in low:
        wh = item["warehouse_code"]
        sku = item["sku"]
        current_qty = item["current_qty"]
        min_qty = item["min_qty"]
        max_qty = item["max_qty"]
        category = item["category"]
        product_name = item["product_name"]

        # Demand prediction
        predicted_demand_week = _forecast_demand(db, sku)

        # Category capacity
        category_total = _get_category_total(db, wh, category)
        category_limit = _get_category_limit(db, wh, category)

        # Calculate reorder qty
        reorder_qty = calc_reorder_qty(
            current_qty, min_qty, max_qty,
            predicted_demand_week,
            category_total, category_limit,
        )

        if reorder_qty <= 0:
            continue

        # Get dealers
        dealers = get_dealers_for_warehouse(db, wh)
        if not dealers:
            continue

        # Contact dealer (primary first)
        dealer = dealers[0]
        dealer_email = dealer.get("email", "")
        dealer_name = dealer.get("name", "Dealer")

        order_id = f"REO-{uuid4().hex[:8].upper()}"
        subject = f"Supply Order {order_id} - {product_name} for {wh}"
        body = f"""
Supply Chain Reorder Request

Order ID: {order_id}
Warehouse: {wh}
Product: {product_name} (SKU: {sku})
Quantity: {reorder_qty} units
Current Stock: {current_qty}
Minimum Threshold: {min_qty}
Predicted Weekly Demand: {predicted_demand_week:.0f}

Please confirm availability and delivery timeline.
From: {from_email}
"""

        sent = send_order_email(dealer_email, subject, body)

        order_doc = {
            "order_id": order_id,
            "warehouse_code": wh,
            "sku": sku,
            "product_name": product_name,
            "quantity": reorder_qty,
            "current_qty": current_qty,
            "min_qty": min_qty,
            "max_qty": max_qty,
            "predicted_demand_week": predicted_demand_week,
            "dealer_email": dealer_email,
            "dealer_name": dealer_name,
            "dealer_priority": dealer.get("dealer_priority", 1),
            "email_sent": sent,
            "status": "pending",
            "source": "reorder_agent",
            "created_at": datetime.now(timezone.utc),
        }

        try:
            db.ai_supply_orders.insert_one(order_doc)
            orders_created.append({
                "order_id": order_id,
                "warehouse_code": wh,
                "sku": sku,
                "quantity": reorder_qty,
                "dealer_email": dealer_email,
            })
        except Exception as e:
            logger.exception("Failed to store ai_supply_order: %s", e)

    return {
        "low_stock_count": len(low),
        "orders_created": len(orders_created),
        "orders": orders_created,
    }
