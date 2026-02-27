from fastapi import APIRouter, Depends, HTTPException
from pymongo.database import Database

from core.db import get_db
from core.deps import get_current_user, require_admin
from models.schemas import OrderCreateRequest, OrderCreateResponse, OrderDetailResponse
from services.order_service import create_order, get_order

router = APIRouter(prefix="/api/orders", tags=["orders"])


def _resolve_items(req: OrderCreateRequest) -> list[dict]:
    """Build items list from request (multi-item or single sku/quantity)."""
    if req.items:
        return [{"sku": i.sku, "quantity": i.quantity} for i in req.items]
    if not req.sku or req.quantity is None:
        raise HTTPException(status_code=400, detail="sku and quantity are required when items are not provided")
    return [{"sku": req.sku, "quantity": req.quantity}]


@router.post("", response_model=OrderCreateResponse)
def create(
    req: OrderCreateRequest,
    db: Database = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> OrderCreateResponse:
    items = _resolve_items(req)
    role = user.get("role")
    if role == "user":
        customer_id = user.get("customer_id")
    else:
        customer_id = req.customer_id or user.get("customer_id")
    if not customer_id:
        raise HTTPException(status_code=400, detail="customer_id is required")

    result = create_order(
        db,
        items=items,
        customer_id=customer_id,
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
def detail(
    order_id: str,
    db: Database = Depends(get_db),
    user: dict = Depends(get_current_user),
) -> OrderDetailResponse:
    order = get_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if user.get("role") == "user" and order.get("customer_id") != user.get("customer_id"):
        raise HTTPException(status_code=403, detail="Access denied")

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


@router.get("", response_model=list[OrderDetailResponse])
def list_orders(
    db: Database = Depends(get_db),
    _admin: dict = Depends(require_admin),
) -> list[OrderDetailResponse]:
    """Admin-only: list all orders."""
    orders = list(db.orders.find({}, {"_id": 0}).sort("created_at", -1))
    result: list[OrderDetailResponse] = []
    for order in orders:
        items = order.get("items")
        if items:
            sku = items[0]["sku"] if items else ""
            quantity = sum(i.get("quantity", 0) for i in items)
        else:
            sku = order.get("sku", "")
            quantity = int(order.get("quantity", 0))

        result.append(
            OrderDetailResponse(
                order_id=order["order_id"],
                sku=sku,
                quantity=quantity,
                customer_id=order["customer_id"],
                status=order["status"],
                allocated_warehouse=order["allocated_warehouse"],
                shipment_id=order.get("shipment_id", ""),
                payment_status=order.get("payment_status", "pending"),
            )
        )
    return result
