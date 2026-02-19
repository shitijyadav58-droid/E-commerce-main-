from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from datetime import datetime


class HealthResponse(BaseModel):
    status: str


class DemandForecastRequest(BaseModel):
    history: List[float] = Field(..., description="Historical demand values in order")


class DemandForecastResponse(BaseModel):
    prediction: float


class PaymentValidationRequest(BaseModel):
    tx_hash: str
    network: str
    from_address: Optional[str] = None
    to_address: Optional[str] = None
    amount_wei: Optional[int] = None


class PaymentResponse(BaseModel):
    tx_hash: Optional[str]


class ProductPayload(BaseModel):
    sku: str
    name: str
    description: str
    attributes: Dict[str, Any] = Field(default_factory=dict)


class InventoryUpdate(BaseModel):
    sku: str
    qty: int
    metadata: Optional[Dict[str, Any]] = None


class InventoryThreshold(BaseModel):
    sku: str
    min_qty: int


class UploadProductRequest(BaseModel):
    product: ProductPayload
    inventory_update: Optional[InventoryUpdate] = None
    inventory_thresholds: Optional[List[InventoryThreshold]] = None


class DemandRequest(BaseModel):
    sku: str
    history: List[float]


class ShipmentUpdate(BaseModel):
    shipment_id: str
    status: str
    location: str
    updated_at: datetime
    expected_at: Optional[datetime] = None


class PlaceOrderRequest(BaseModel):
    order_id: Optional[str] = None
    customer_query: str
    inventory_thresholds: Optional[List[InventoryThreshold]] = None
    payment_required: bool = False
    payment_request: Optional[PaymentValidationRequest] = None
    demand_request: Optional[DemandRequest] = None
    shipment_update: Optional[ShipmentUpdate] = None
    inventory_update: Optional[InventoryUpdate] = None


class OrchestratorResponse(BaseModel):
    order_id: Optional[str] = None
    events: List[Dict[str, Any]] = Field(default_factory=list)
    results: Dict[str, Any] = Field(default_factory=dict)


class TrackResponse(BaseModel):
    order_id: str
    status: str
    events: List[Dict[str, Any]] = Field(default_factory=list)
    state: Dict[str, Any] = Field(default_factory=dict)


# New API contract models

class ProductSummary(BaseModel):
    sku: str
    name: str
    price: float
    currency: str
    brand: str
    category: str
    stock_available: bool


class ProductDetail(BaseModel):
    sku: str
    name: str
    description: str
    attributes: Dict[str, Any]
    total_stock: int
    warehouse_distribution: Dict[str, int]


class ProductListResponse(BaseModel):
    page: int
    page_size: int
    total: int
    items: List[ProductSummary]


class SearchResult(BaseModel):
    product: ProductSummary
    relevance_score: float


class SearchResponse(BaseModel):
    query: str
    results: List[SearchResult]


class InventoryItem(BaseModel):
    warehouse_code: str
    sku: str
    quantity: int
    category: str
    brand: str
    bin_location: str


class WarehouseResponse(BaseModel):
    warehouse_code: str
    products: List[InventoryItem]


class WarehousesResponse(BaseModel):
    warehouses: List[WarehouseResponse]


class OrderCreateRequest(BaseModel):
    sku: str
    quantity: int
    customer_id: str


class OrderCreateResponse(BaseModel):
    order_id: str
    status: str
    allocated_warehouse: str


class OrderDetailResponse(BaseModel):
    order_id: str
    sku: str
    quantity: int
    customer_id: str
    status: str
    allocated_warehouse: str
    shipment_id: str
    payment_status: str


class ShipmentTrackingResponse(BaseModel):
    shipment_id: str
    status: str
    location: str
    eta: datetime
    map_enabled: bool = False
    message: str = "Live map tracking currently unavailable"


class ChatRequest(BaseModel):
    message: str


class ChatResponse(BaseModel):
    reply: str
    intent: str
    confidence: float


class PaymentStatusResponse(BaseModel):
    tx_hash: str
    network: str
    status: str
    amount_eth: float


class AIOpsForecastResponse(BaseModel):
    sku: str
    predicted_demand: int
    recommended_warehouse: str
    confidence: float
