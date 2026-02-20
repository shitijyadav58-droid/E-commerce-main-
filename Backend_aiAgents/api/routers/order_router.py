from fastapi import APIRouter, Depends, HTTPException
from pymongo.database import Database

from core.db import get_db
from models.schemas import OrderCreateRequest, OrderCreateResponse, OrderDetailResponse
from services.order_service import create_order, get_order

router = APIRouter(prefix="/api/orders", tags=["orders"])


def _resolve_items(req: OrderCreateRequest) -> list[dict]:
    """Build items list from request (multi-item or single sku/quantity)."""
    if req.items:
        return [{"sku": i.sku, "quantity": i.quantity} for i in req.items]
    return [{"sku": req.sku, "quantity": req.quantity}]


@router.post("", response_model=OrderCreateResponse)
def create(req: OrderCreateRequest, db: Database = Depends(get_db)) -> OrderCreateResponse:
    items = _resolve_items(req)
    result = create_order(
        db,
        items=items,
        customer_id=req.customer_id,
        payment_method=req.payment_method,
        payment_completed=req.payment_completed,
        tx_hash=req.tx_hash,
        stripe_payment_id=req.stripe_payment_id,
    )

    return OrderCreateResponse(
        order_id=result.get("order_id"),
        cart_id=result.get("cart_id"),
        status=result["status"],
        allocated_warehouse=result.get("allocated_warehouse"),
        shipment_id=result.get("shipment_id"),
        message=result.get("message", ""),
    )


@router.get("/{order_id}", response_model=OrderDetailResponse)
def detail(order_id: str, db: Database = Depends(get_db)) -> OrderDetailResponse:
    order = get_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    # Backward compat: old orders have sku/quantity at top level
    items = order.get("items")
    if items:
        sku = items[0]["sku"] if items else ""
        quantity = sum(i.get("quantity", 0) for i in items)
    else:
        sku = order.get("sku", "")
        quantity = int(order.get("quantity", 0))

    return OrderDetailResponse(
        order_id=order["order_id"],
        sku=sku,
        quantity=quantity,
        customer_id=order["customer_id"],
        status=order["status"],
        allocated_warehouse=order["allocated_warehouse"],
        shipment_id=order.get("shipment_id", ""),
        payment_status=order.get("payment_status", "pending"),
    )
