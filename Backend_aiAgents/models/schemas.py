from enum import Enum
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
    price: float
    currency: str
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
    price: float = 0.0
    currency: str = "USD"


class WarehouseResponse(BaseModel):
    warehouse_code: str
    products: List[InventoryItem]


class WarehousesResponse(BaseModel):
    warehouses: List[WarehouseResponse]


class PaymentMethod(str, Enum):
    CASH_ON_DELIVERY = "cash_on_delivery"
    STRIPE = "stripe"
    ETH = "eth"
    MATIC = "matic"


class OrderItem(BaseModel):
    sku: str
    quantity: int


class OrderCreateRequest(BaseModel):
    sku: Optional[str] = None
    quantity: Optional[int] = None
    customer_id: Optional[str] = None
    payment_method: str = "cash_on_delivery"  # cash_on_delivery | stripe | eth | matic
    payment_completed: bool = False  # true if Stripe/ETH/Matic payment already confirmed
    tx_hash: Optional[str] = None  # for eth/matic
    stripe_payment_id: Optional[str] = None  # for stripe
    items: Optional[List[OrderItem]] = None  # multi-item order; if set, overrides sku/quantity


class OrderCreateResponse(BaseModel):
    order_id: Optional[str] = None
    cart_id: Optional[str] = None
    status: str
    allocated_warehouse: Optional[str] = None
    shipment_id: Optional[str] = None
    message: str = ""  # e.g. "Order confirmed" vs "Added to cart - complete payment to place order"
    checkout_url: Optional[str] = None


class OrderDetailResponse(BaseModel):
    order_id: str
    sku: str
    quantity: int
    customer_id: str
    status: str
    allocated_warehouse: str
    shipment_id: str
    payment_status: str


class CartItemResponse(BaseModel):
    sku: str
    quantity: int
    name: str
    price: float
    currency: str


class CartResponse(BaseModel):
    cart_id: str
    customer_id: str
    items: List[CartItemResponse]
    payment_method: str
    payment_status: str


class CartCheckoutRequest(BaseModel):
    tx_hash: Optional[str] = None
    stripe_payment_id: Optional[str] = None


class CartPaymentSessionResponse(BaseModel):
    cart_id: str
    checkout_url: str
    session_id: str


class CartItemRequest(BaseModel):
    sku: str
    quantity: int


class CartCreateRequest(BaseModel):
    items: List[CartItemRequest]
    payment_method: str = "stripe"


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
    payment_id: str
    network: str
    status: str
    amount: float
    currency: str = "USD"


class PaymentRecordRequest(BaseModel):
    """Record a crypto payment for testing / webhook."""
    tx_hash: str
    network: str  # eth | matic
    status: str = "confirmed"
    amount: float = 0.0
    currency: str = "ETH"
    customer_id: Optional[str] = None


class StripePaymentRecordRequest(BaseModel):
    """Record a Stripe payment for testing / webhook."""
    stripe_payment_id: str
    status: str = "confirmed"
    amount: float = 0.0
    currency: str = "USD"
    customer_id: Optional[str] = None


class AIOpsForecastResponse(BaseModel):
    sku: str
    predicted_demand: int
    recommended_warehouse: str
    confidence: float


class ReorderRunResponse(BaseModel):
    low_stock_count: int
    orders_created: int
    orders: List[Dict[str, Any]]


class AISupplyOrderResponse(BaseModel):
    order_id: str
    warehouse_code: str
    sku: str
    product_name: str
    quantity: int
    current_qty: int
    min_qty: int
    max_qty: int
    dealer_email: str
    status: str
    created_at: datetime


class SignupRequest(BaseModel):
    email: str
    password: str
    name: Optional[str] = None


class LoginRequest(BaseModel):
    email: str
    password: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    customer_id: Optional[str] = None
