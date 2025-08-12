from enum import Enum
from datetime import datetime, timezone
from pydantic import BaseModel, Field

class OrderStatus(str, Enum):
    PENDING = "PENDING"
    PAID = "PAID"
    SHIPPED = "SHIPPED"
    CANCELED = "CANCELED"

class OrderCreate(BaseModel):
    product_id: int = Field(..., ge=1)
    quantity: int   = Field(..., ge=1)

class Order(BaseModel):
    id: int = Field(..., ge=1)
    product_id: int = Field(..., ge=1)
    quantity: int   = Field(..., ge=1)
    status: OrderStatus = OrderStatus.PENDING
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class OrderStatusUpdate(BaseModel):
    status: OrderStatus
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    