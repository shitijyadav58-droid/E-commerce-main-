"""Reorder API: run reorder agent, list AI supply orders."""

from fastapi import APIRouter, Depends
from pymongo.database import Database

from core.db import get_db
from models.schemas import ReorderRunResponse
from services.reorder_service import run_reorder_cycle, get_low_stock_items
from agents.reorder import ReorderAgent

router = APIRouter(prefix="/api/reorder", tags=["reorder"])


@router.post("/run", response_model=ReorderRunResponse)
def run_reorder(db: Database = Depends(get_db)) -> ReorderRunResponse:
    """Run reorder cycle: check low stock, predict demand, contact dealers, store AI orders."""
    result = run_reorder_cycle(db)
    return ReorderRunResponse(
        low_stock_count=result["low_stock_count"],
        orders_created=result["orders_created"],
        orders=result["orders"],
    )


@router.get("/low-stock")
def low_stock(db: Database = Depends(get_db)):
    """List items below their minimum threshold (for monitoring)."""
    return get_low_stock_items(db)


@router.get("/ai-orders")
def list_ai_orders(db: Database = Depends(get_db)):
    """List all supply orders created by the AI reorder agent."""
    orders = list(
        db.ai_supply_orders.find({}, {"_id": 0}).sort("created_at", -1).limit(100)
    )
    for o in orders:
        if "created_at" in o and hasattr(o["created_at"], "isoformat"):
            o["created_at"] = o["created_at"].isoformat()
    return orders
