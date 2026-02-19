from fastapi import APIRouter, Depends, HTTPException
from pymongo.database import Database

from core.db import get_db
from models.schemas import ShipmentTrackingResponse
from services.tracking_service import get_tracking, build_tracking_response

router = APIRouter(prefix="/api/tracking", tags=["tracking"])


@router.get("/{shipment_id}", response_model=ShipmentTrackingResponse)
def track(shipment_id: str, db: Database = Depends(get_db)) -> ShipmentTrackingResponse:
    shipment = get_tracking(db, shipment_id)
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found")
    payload = build_tracking_response(shipment)
    return ShipmentTrackingResponse(**payload)
