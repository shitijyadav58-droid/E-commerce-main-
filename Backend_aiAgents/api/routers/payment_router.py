from fastapi import APIRouter, Depends
from pymongo.database import Database

from core.db import get_db
from core.deps import get_current_user, require_admin
from models.schemas import PaymentStatusResponse, PaymentRecordRequest, StripePaymentRecordRequest
from services.payment_service import (
    get_payment_status,
    get_stripe_payment,
    build_mock_payment,
    record_payment,
    record_stripe_payment,
)

router = APIRouter(prefix="/api/payment", tags=["payment"])


@router.post("/crypto", response_model=PaymentStatusResponse)
def record_crypto_payment(
    req: PaymentRecordRequest,
    db: Database = Depends(get_db),
    _admin: dict = Depends(require_admin),
) -> PaymentStatusResponse:
    """Record ETH/Matic payment for testing or webhook. Use this before creating order with tx_hash."""
    doc = record_payment(db, req.tx_hash, req.network, req.status, req.amount_eth)
    return PaymentStatusResponse(**doc)


@router.post("/stripe")
def record_stripe(
    req: StripePaymentRecordRequest,
    db: Database = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    """Record Stripe payment for testing or webhook. Use before creating order with stripe_payment_id."""
    return record_stripe_payment(db, req.stripe_payment_id, req.status)


@router.post("")
def record_stripe_root(
    req: StripePaymentRecordRequest,
    db: Database = Depends(get_db),
    _admin: dict = Depends(require_admin),
):
    """Record Stripe payment for testing or webhook (alias)."""
    return record_stripe_payment(db, req.stripe_payment_id, req.status)


@router.get("/{tx_hash}", response_model=PaymentStatusResponse)
def payment_status(
    tx_hash: str,
    db: Database = Depends(get_db),
    _user: dict = Depends(get_current_user),
) -> PaymentStatusResponse:
    payment = get_payment_status(db, tx_hash)
    if not payment:
        payment = build_mock_payment(tx_hash)
    return PaymentStatusResponse(**payment)


@router.get("/stripe/{stripe_payment_id}", response_model=PaymentStatusResponse)
def stripe_payment_status(
    stripe_payment_id: str,
    db: Database = Depends(get_db),
    _admin: dict = Depends(require_admin),
) -> PaymentStatusResponse:
    payment = get_stripe_payment(db, stripe_payment_id)
    if not payment:
        return PaymentStatusResponse(
            tx_hash=stripe_payment_id,
            network="stripe",
            status="not_found",
            amount_eth=0.0,
        )
    # Map to existing response model
    return PaymentStatusResponse(
        tx_hash=payment.get("stripe_payment_id", stripe_payment_id),
        network="stripe",
        status=payment.get("status", "unknown"),
        amount_eth=0.0,
    )
