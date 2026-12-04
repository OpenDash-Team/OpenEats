from datetime import datetime, timezone
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ..core.identifiers import generate_id


class DeliveryStatus(StrEnum):
    # pending -> assigned (driver set) -> picked_up -> delivered; pending and assigned can be cancelled
    PENDING = "pending"
    ASSIGNED = "assigned"
    PICKED_UP = "picked_up"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class Delivery(BaseModel):
    id: str = Field(default_factory=generate_id, frozen=True)
    orderId: str
    restaurantId: str
    driverId: str | None = None
    status: DeliveryStatus = DeliveryStatus.PENDING
    createdAt: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class DeliveryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    orderId: str = Field(min_length=1, description="Order to deliver, it must be ready")
    driverId: str | None = Field(None, description="Driver to assign now, can also be assigned later")


class DriverAssign(BaseModel):
    model_config = ConfigDict(extra="forbid")

    driverId: str = Field(min_length=1)


class DeliveryProgress(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal[DeliveryStatus.PICKED_UP, DeliveryStatus.DELIVERED]
