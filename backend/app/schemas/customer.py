from enum import StrEnum

from pydantic import BaseModel, Field

from ..core.identifiers import generate_id


class CustomerRole(StrEnum):
    CUSTOMER = "customer"
    OWNER = "owner"
    ADMIN = "admin"  # can't register through the API, only seeded in the data


class Customer(BaseModel):
    """A customer as it is stored in customers.json (includes the password hash)."""

    id: str = Field(default_factory=generate_id, frozen=True)
    name: str
    email: str
    hashedPassword: str
    tokenVersion: int = 0
    telephone: str | None = None
    address: str | None = None
    role: CustomerRole = CustomerRole.CUSTOMER
    isActive: bool = True


class CustomerResponse(BaseModel):
    """What the API sends back about a customer. Never includes the password hash."""

    id: str
    name: str
    email: str
    telephone: str | None = None
    address: str | None = None
    role: CustomerRole
    isActive: bool
