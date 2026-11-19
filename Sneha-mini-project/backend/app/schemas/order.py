from decimal import Decimal
from datetime import datetime
from typing import List

from pydantic import BaseModel


class OrderItemCreate(BaseModel):
    product_id: int
    quantity: int


class OrderCreate(BaseModel):
    items: List[OrderItemCreate]
    delivery_address: str


class OrderItemOut(BaseModel):
    product_id: int
    quantity: int
    unit_price: Decimal

    class Config:
        from_attributes = True


class OrderOut(BaseModel):
    id: int
    status: str
    total: Decimal
    delivery_address: str
    created_at: datetime
    items: List[OrderItemOut]

    class Config:
        from_attributes = True


class CheckoutResponse(BaseModel):
    checkout_url: str
    order_id: int

