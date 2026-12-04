from datetime import datetime, timezone
from decimal import Decimal
from enum import StrEnum
from typing import Self
from pydantic import BaseModel, ConfigDict, Field
from ..core.identifiers import generate_id


class OrderStatus(StrEnum):
    PLACED = "placed"
    PREPARING = "preparing"
    READY_FOR_DELIVERY = "ready_for_delivery"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    COMPLETED = "delivered"
    CANCELLED = "cancelled"

    @classmethod
    def _missing_(cls, value: object) -> Self | None:
        if value in ("pending", "ready"):
            return cls.READY_FOR_DELIVERY if value == "ready" else cls.PLACED
        return None


class OrderItem(BaseModel):
    menuItemId: str
    name: str = Field(min_length=1)
    quantity: int = Field(strict=True, ge=1, le=99)
    unitPrice: Decimal = Field(ge=0) # to calculate money value precisely
    lineTotal: Decimal = Field(ge=0)


class OrderStatusChange(BaseModel):
    status: OrderStatus
    changedAt: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    actorId: str | None = None
    actorRole: str | None = None
    reason: str | None = Field(default=None, min_length=1, max_length=500)


class OrderStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: OrderStatus


class OrderCancellation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reason: str | None = Field(default=None, min_length=1, max_length=500)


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
    completedAt: datetime | None = None
    cancelledAt: datetime | None = None
    statusHistory: list[OrderStatusChange] = Field(default_factory=list)

    def record_status_change(
        self,
        status: OrderStatus,
        actor_id: str | None = None,
        actor_role: str | None = None,
        reason: str | None = None,
    ) -> None:
        changed_at = datetime.now(timezone.utc)
        self.status = status
        self.statusHistory.append(
            OrderStatusChange(
                status=status,
                changedAt=changed_at,
                actorId=actor_id,
                actorRole=actor_role,
                reason=reason,
            )
        )
        if status == OrderStatus.DELIVERED:
            self.completedAt = changed_at
        elif status == OrderStatus.CANCELLED:
            self.cancelledAt = changed_at