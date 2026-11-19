from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel


class ProductCreate(BaseModel):
    category_id: int
    name: str
    description: Optional[str] = None
    price: Decimal
    image_url: Optional[str] = None
    is_vegetarian: bool = True
    available: bool = True


class ProductUpdate(BaseModel):
    category_id: Optional[int] = None
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[Decimal] = None
    image_url: Optional[str] = None
    is_vegetarian: Optional[bool] = None
    available: Optional[bool] = None


class CategoryCreate(BaseModel):
    name: str
    slug: str
    image_url: Optional[str] = None
    is_active: bool = True


class CategoryUpdate(BaseModel):
    name: Optional[str] = None
    slug: Optional[str] = None
    image_url: Optional[str] = None
    is_active: Optional[bool] = None


class OrderStatusUpdate(BaseModel):
    status: str


class AdminOrderItemOut(BaseModel):
    product_id: int
    product_name: Optional[str] = None
    quantity: int
    unit_price: Decimal

    class Config:
        from_attributes = True


class AdminOrderOut(BaseModel):
    id: int
    user_id: int
    user_name: Optional[str] = None
    user_email: Optional[str] = None
    status: str
    total: Decimal
    delivery_address: str
    created_at: datetime
    items: List[AdminOrderItemOut] = []


class AdminUserOut(BaseModel):
    id: int
    email: str
    name: str
    phone: Optional[str] = None
    address: Optional[str] = None
    role: str
    is_active: bool
    created_at: datetime
    total_orders: int = 0
    total_spent: Decimal = Decimal("0.00")


class UserStatusUpdate(BaseModel):
    is_active: bool


class DashboardStats(BaseModel):
    total_users: int
    total_orders: int
    total_products: int
    total_revenue: Decimal
    pending_orders: int
    paid_orders: int
    delivered_orders: int
    avg_order_value: Decimal
    feedback_count: int
    avg_rating: float


class TimeSeriesPoint(BaseModel):
    date: str
    orders: int
    revenue: Decimal


class CategorySalesPoint(BaseModel):
    category: str
    orders: int
    revenue: Decimal


class TopProductPoint(BaseModel):
    product_id: int
    name: str
    qty_sold: int
    revenue: Decimal


class DashboardResponse(BaseModel):
    stats: DashboardStats
    recent_orders: List[AdminOrderOut]
    sales_last_7_days: List[TimeSeriesPoint]


class SalesReportResponse(BaseModel):
    range: str
    series: List[TimeSeriesPoint]
    by_category: List[CategorySalesPoint]
    top_products: List[TopProductPoint]
    summary: DashboardStats
