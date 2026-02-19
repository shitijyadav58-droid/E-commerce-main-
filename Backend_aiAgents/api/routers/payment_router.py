from fastapi import APIRouter, Depends
from pymongo.database import Database

from core.db import get_db
from models.schemas import PaymentStatusResponse
from services.payment_service import get_payment_status, build_mock_payment

router = APIRouter(prefix="/api/payment", tags=["payment"])


@router.get("/{tx_hash}", response_model=PaymentStatusResponse)
def payment_status(tx_hash: str, db: Database = Depends(get_db)) -> PaymentStatusResponse:
    payment = get_payment_status(db, tx_hash)
    if not payment:
        payment = build_mock_payment(tx_hash)
    return PaymentStatusResponse(**payment)
