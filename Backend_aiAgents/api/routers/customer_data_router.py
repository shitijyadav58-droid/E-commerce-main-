from fastapi import APIRouter, Depends, HTTPException
from pymongo.database import Database

from core.db import get_db
from core.deps import get_current_user, require_admin
from services.customer_data_service import get_customer_record

router = APIRouter(prefix="/api", tags=["customer-data"])


def _authorize(customer_id: str, user: dict):
    if user.get("role") == "admin":
        return
    if user.get("customer_id") != customer_id:
        raise HTTPException(status_code=403, detail="Access denied")


@router.get("/{customer_id}/orders/{order_id}")
def get_customer_order(
    customer_id: str,
    order_id: str,
    db: Database = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    _authorize(customer_id, user)
    record = get_customer_record(db, customer_id, "order", "order_id", order_id)
    if not record:
        raise HTTPException(status_code=404, detail="Order not found")
    return record


@router.get("/{customer_id}/orders")
def list_customer_orders(
    customer_id: str,
    db: Database = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    _authorize(customer_id, user)
    try:
        records = list(
            db[customer_id].find({"_type": "order"}, {"_id": 0}).sort("created_at", -1)
        )
    except Exception:
        records = []
    return {"orders": records}


@router.get("/{customer_id}/shipments/{shipment_id}")
def get_customer_shipment(
    customer_id: str,
    shipment_id: str,
    db: Database = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    _authorize(customer_id, user)
    record = get_customer_record(db, customer_id, "shipment", "shipment_id", shipment_id)
    if not record:
        raise HTTPException(status_code=404, detail="Shipment not found")
    return record


@router.get("/{customer_id}/cart")
def get_customer_cart(
    customer_id: str,
    db: Database = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    _authorize(customer_id, user)
    record = get_customer_record(db, customer_id, "cart", "payment_status", "pending")
    if not record:
        raise HTTPException(status_code=404, detail="Cart not found")
    return record


@router.get("/{customer_id}/payments/{payment_id}")
def get_customer_payment(
    customer_id: str,
    payment_id: str,
    db: Database = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    _authorize(customer_id, user)
    record = get_customer_record(db, customer_id, "payment", "stripe_payment_id", payment_id)
    if not record:
        # try tx_hash
        record = get_customer_record(db, customer_id, "payment", "tx_hash", payment_id)
    if not record:
        raise HTTPException(status_code=404, detail="Payment not found")
    return record
