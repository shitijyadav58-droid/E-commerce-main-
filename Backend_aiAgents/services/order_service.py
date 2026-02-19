from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, Any
from uuid import uuid4


def _allocate_warehouse(db, sku: str, quantity: int) -> str:
    """Find warehouse with sufficient stock for the SKU."""
    try:
        # Find warehouses with available stock
        inventory_items = list(
            db.inventory_by_warehouse.find(
                {"sku": sku, "qty": {"$gte": quantity}},
                {"_id": 0}
            ).sort("qty", -1)  # Sort by quantity descending
        )
        
        if inventory_items:
            # Return warehouse with highest stock
            return inventory_items[0].get("warehouse_code", "WH-N")
        
        # If no warehouse has enough, find warehouse with any stock
        any_stock = list(
            db.inventory_by_warehouse.find(
                {"sku": sku, "qty": {"$gt": 0}},
                {"_id": 0}
            ).sort("qty", -1)
        )
        
        if any_stock:
            return any_stock[0].get("warehouse_code", "WH-N")
        
        # Fallback: get first warehouse from warehouses collection
        warehouse = db.warehouses.find_one({}, {"_id": 0})
        if warehouse:
            return warehouse.get("code", "WH-N")
        
        return "WH-N"  # Final fallback
    except Exception:
        return "WH-N"


def create_order(db, sku: str, quantity: int, customer_id: str) -> Dict[str, Any]:
    """Create a new order and allocate warehouse."""
    order_id = f"ORD-{uuid4().hex[:8].upper()}"
    shipment_id = f"SHP-{uuid4().hex[:8].upper()}"
    allocated_warehouse = _allocate_warehouse(db, sku, quantity)

    order = {
        "order_id": order_id,
        "sku": sku,
        "quantity": quantity,
        "customer_id": customer_id,
        "status": "confirmed",
        "allocated_warehouse": allocated_warehouse,
        "shipment_id": shipment_id,
        "payment_status": "pending",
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
    except Exception:
        pass

    return order


def get_order(db, order_id: str) -> Dict[str, Any] | None:
    """Get order by order_id."""
    try:
        order = db.orders.find_one({"order_id": order_id}, {"_id": 0})
        if order:
            return order
    except Exception:
        pass

    return None
