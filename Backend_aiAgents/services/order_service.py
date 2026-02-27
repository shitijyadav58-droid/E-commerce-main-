"""Order service: creates orders when payment complete, or adds to cart when pending."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, Any, List
from uuid import uuid4

from services.payment_service import is_payment_complete
from services.cart_service import add_to_cart
from services.customer_data_service import record_customer_item


def _allocate_warehouse(db, sku: str, quantity: int) -> str:
    """Find warehouse with sufficient stock for the SKU."""
    try:
        inventory_items = list(
            db.inventory_by_warehouse.find(
                {"sku": sku, "qty": {"$gte": quantity}},
                {"_id": 0}
            ).sort("qty", -1)
        )

        if inventory_items:
            return inventory_items[0].get("warehouse_code", "WH-N")

        any_stock = list(
            db.inventory_by_warehouse.find(
                {"sku": sku, "qty": {"$gt": 0}},
                {"_id": 0}
            ).sort("qty", -1)
        )

        if any_stock:
            return any_stock[0].get("warehouse_code", "WH-N")

        warehouse = db.warehouses.find_one({}, {"_id": 0})
        if warehouse:
            return warehouse.get("code", "WH-N")

        return "WH-N"
    except Exception:
        return "WH-N"


def _get_product_info(db, sku: str) -> Dict[str, Any]:
    """Get product name, price, currency from catalog."""
    prod = db.catalog.find_one({"sku": sku}, {"_id": 0})
    if prod:
        price = float(prod.get("price") or prod.get("attributes", {}).get("price", 0))
        currency = str(prod.get("currency") or prod.get("attributes", {}).get("currency", "USD"))
        return {"name": prod.get("name", sku), "price": price, "currency": currency}
    return {"name": sku, "price": 0.0, "currency": "USD"}


def _store_ordered_products(db, order_id: str, shipment_id: str, items: List[Dict], allocated_warehouse: str) -> None:
    """Store ordered product snapshots in ordered_products collection."""
    now = datetime.now(timezone.utc)
    for it in items:
        sku = it.get("sku", "")
        qty = int(it.get("quantity", 1))
        info = _get_product_info(db, sku)
        doc = {
            "order_id": order_id,
            "shipment_id": shipment_id,
            "sku": sku,
            "quantity": qty,
            "product_name": info["name"],
            "unit_price": info["price"],
            "currency": info["currency"],
            "allocated_warehouse": allocated_warehouse,
            "created_at": now,
        }
        try:
            db.ordered_products.insert_one(doc)
        except Exception:
            pass


def create_order(
    db,
    items: List[Dict[str, Any]],
    customer_id: str,
    payment_method: str = "cash_on_delivery",
    payment_completed: bool = False,
    tx_hash: str | None = None,
    stripe_payment_id: str | None = None,
) -> Dict[str, Any]:
    """
    Create order or add to cart based on payment status.
    - If payment complete: create order, shipment, ordered_products. Return order_id, shipment_id.
    - If payment incomplete: add to cart. Return cart_id.
    items = [{"sku": str, "quantity": int}]
    """
    payment_ok = is_payment_complete(
        db, payment_method, payment_completed, tx_hash, stripe_payment_id
    )

    if not payment_ok:
        # Store in cart
        cart = add_to_cart(db, customer_id, items, payment_method)
        return {
            "cart_id": cart["cart_id"],
            "order_id": None,
            "shipment_id": None,
            "status": "cart",
            "allocated_warehouse": None,
            "message": "Added to cart. Complete payment to place order.",
        }

    # Payment complete: create order and shipment
    order_id = f"ORD-{uuid4().hex[:8].upper()}"
    shipment_id = f"SHP-{uuid4().hex[:8].upper()}"

    # Use first item for warehouse allocation (simplified; could aggregate)
    first = items[0]
    sku = first.get("sku", "")
    qty = int(first.get("quantity", 1))
    allocated_warehouse = _allocate_warehouse(db, sku, qty)

    payment_status = "completed"
    if payment_method == "cash_on_delivery":
        payment_status = "cod_pending"

    order = {
        "order_id": order_id,
        "items": items,
        "customer_id": customer_id,
        "status": "confirmed",
        "allocated_warehouse": allocated_warehouse,
        "shipment_id": shipment_id,
        "payment_status": payment_status,
        "payment_method": payment_method,
        "created_at": datetime.now(timezone.utc),
    }

    try:
        db.orders.insert_one(order)

        db.shipments.update_one(
            {"shipment_id": shipment_id},
            {
                "$set": {
                    "shipment_id": shipment_id,
                    "sku": sku,
                    "warehouse_code": allocated_warehouse,
                    "status": "preparing",
                    "location": allocated_warehouse,
                    "updated_at": datetime.now(timezone.utc),
                    "expected_at": datetime.now(timezone.utc),
                    "eta": datetime.now(timezone.utc),
                    "delayed": False,
                    "source": "order_service",
                }
            },
            upsert=True,
        )

        _store_ordered_products(db, order_id, shipment_id, items, allocated_warehouse)

        # Store order + shipment in per-customer collection
        record_customer_item(db, customer_id, "order", order)
        shipment_doc = {
            "shipment_id": shipment_id,
            "order_id": order_id,
            "sku": sku,
            "warehouse_code": allocated_warehouse,
            "status": "preparing",
            "location": allocated_warehouse,
            "updated_at": datetime.now(timezone.utc),
            "expected_at": datetime.now(timezone.utc),
            "eta": datetime.now(timezone.utc),
            "delayed": False,
            "source": "order_service",
        }
        record_customer_item(db, customer_id, "shipment", shipment_doc)

    except Exception:
        pass

    return {
        "cart_id": None,
        "order_id": order_id,
        "shipment_id": shipment_id,
        "status": "confirmed",
        "allocated_warehouse": allocated_warehouse,
        "message": "Order confirmed. Shipment created.",
    }


def get_order(db, order_id: str) -> Dict[str, Any] | None:
    """Get order by order_id."""
    try:
        order = db.orders.find_one({"order_id": order_id}, {"_id": 0})
        if order:
            return order
    except Exception:
        pass

    return None
