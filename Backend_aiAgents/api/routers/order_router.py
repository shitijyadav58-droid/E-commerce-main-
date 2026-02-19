from fastapi import APIRouter, Depends, HTTPException
from pymongo.database import Database

from core.db import get_db
from models.schemas import OrderCreateRequest, OrderCreateResponse, OrderDetailResponse
from services.order_service import create_order, get_order

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.post("", response_model=OrderCreateResponse)
def create(req: OrderCreateRequest, db: Database = Depends(get_db)) -> OrderCreateResponse:
    order = create_order(db, req.sku, req.quantity, req.customer_id)
    return OrderCreateResponse(
        order_id=order["order_id"],
        status=order["status"],
        allocated_warehouse=order["allocated_warehouse"],
    )


@router.get("/{order_id}", response_model=OrderDetailResponse)
def detail(order_id: str, db: Database = Depends(get_db)) -> OrderDetailResponse:
    order = get_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return OrderDetailResponse(
        order_id=order["order_id"],
        sku=order["sku"],
        quantity=int(order["quantity"]),
        customer_id=order["customer_id"],
        status=order["status"],
        allocated_warehouse=order["allocated_warehouse"],
        shipment_id=order["shipment_id"],
        payment_status=order.get("payment_status", "pending"),
    )
