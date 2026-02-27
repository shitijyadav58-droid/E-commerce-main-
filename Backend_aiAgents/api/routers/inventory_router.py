from fastapi import APIRouter, Depends, HTTPException
from pymongo.database import Database

from core.db import get_db
from core.deps import require_admin
from models.schemas import WarehousesResponse, WarehouseResponse, InventoryItem
from services.inventory_service import list_warehouses, get_warehouse, get_warehouse_products, get_sku_inventory

router = APIRouter(prefix="/api/inventory", tags=["inventory"])


@router.get("/warehouses", response_model=WarehousesResponse)
def warehouses(
    db: Database = Depends(get_db),
    _admin: dict = Depends(require_admin),
) -> WarehousesResponse:
    """List all warehouses with their products."""
    data = list_warehouses(db)
    warehouses_response = [
        WarehouseResponse(
            warehouse_code=wh["warehouse_code"],
            products=[InventoryItem(**item) for item in wh["products"]],
        )
        for wh in data
    ]
    return WarehousesResponse(warehouses=warehouses_response)


@router.get("/warehouse/{warehouse_code}", response_model=WarehouseResponse)
def warehouse_detail(
    warehouse_code: str,
    db: Database = Depends(get_db),
    _admin: dict = Depends(require_admin),
) -> WarehouseResponse:
    """Get warehouse details with products."""
    wh = get_warehouse(db, warehouse_code)
    if not wh:
        raise HTTPException(status_code=404, detail="Warehouse not found")
    return WarehouseResponse(
        warehouse_code=wh["warehouse_code"],
        products=[InventoryItem(**item) for item in wh["products"]],
    )


@router.get("/warehouse/{warehouse_code}/products", response_model=list[InventoryItem])
def warehouse_products(
    warehouse_code: str,
    db: Database = Depends(get_db),
    _admin: dict = Depends(require_admin),
) -> list[InventoryItem]:
    """Get all products in a specific warehouse."""
    items = get_warehouse_products(db, warehouse_code)
    if not items:
        # Check if warehouse exists
        warehouse = db.warehouses.find_one({"code": warehouse_code}, {"_id": 0})
        if not warehouse:
            raise HTTPException(status_code=404, detail="Warehouse not found")
        # Warehouse exists but has no products
        return []
    return [InventoryItem(**item) for item in items]


@router.get("/sku/{sku}", response_model=list[InventoryItem])
def sku_inventory(
    sku: str,
    db: Database = Depends(get_db),
    _admin: dict = Depends(require_admin),
) -> list[InventoryItem]:
    """Get inventory for a specific SKU across all warehouses."""
    items = get_sku_inventory(db, sku)
    if not items:
        # Check if SKU exists in catalog
        product = db.catalog.find_one({"sku": sku}, {"_id": 0})
        if not product:
            raise HTTPException(status_code=404, detail="SKU not found")
        # SKU exists but has no inventory
        return []
    return [InventoryItem(**item) for item in items]
