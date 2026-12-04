from datetime import datetime, timezone
from decimal import Decimal
from enum import StrEnum
from pydantic import BaseModel, Field
from ..core.identifiers import generate_id


class OrderStatus(StrEnum):
    # placed -> preparing -> ready -> out_for_delivery -> delivered, cancelled only from placed
    PLACED = "placed"
    PREPARING = "preparing"
    READY = "ready"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class OrderItem(BaseModel):
    menuItemId: str
    name: str = Field(min_length=1)
    quantity: int = Field(strict=True, ge=1, le=99)
    unitPrice: Decimal = Field(ge=0) # to calculate money value precisely
    lineTotal: Decimal = Field(ge=0)


class Order(BaseModel):
    id: str = Field(default_factory=generate_id, frozen=True)
    customerId: str
    restaurantId: str
    restaurantName: str | None = Field(default=None, min_length=1, frozen=True) #backward compatibility with existing Milestone 2 data
    cartId: str
    items: list[OrderItem] = Field(min_length=1)
    currency: str = Field(min_length=3, max_length=3)
    subtotal: Decimal = Field(ge=0)
    total: Decimal = Field(ge=0)
    deliveryAddress: str = Field(min_length=1)
    createdAt: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    status: OrderStatus = OrderStatus.PLACED