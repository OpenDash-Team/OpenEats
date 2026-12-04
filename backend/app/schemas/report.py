from decimal import Decimal
from pydantic import BaseModel, Field
from .order import OrderStatus

class RestaurantRevenue(BaseModel):
    restaurantId: str
    restaurantName: str | None = None
    currency: str
    revenue: Decimal = Field(ge=0)


class TopMenuItem(BaseModel):
    menuItemId: str
    restaurantId: str
    name: str
    quantity: int = Field(ge=0)


class OrderStatusCount(BaseModel):
    status: OrderStatus
    count: int = Field(ge=0)