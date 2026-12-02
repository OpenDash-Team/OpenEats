from .menu import Menu

from pydantic import BaseModel, Field

from ..core.identifiers import generate_id

class Restaurant(BaseModel):
    type: str = Field("Restaurant", frozen=True, )
    id: str = Field(default_factory=generate_id, frozen=True)
    ownerId: str | None = None
    name: str
    description: str = ""
    address: str
    telephone: str
    openingHours: str
    isActive: bool = True
    hasMenu: Menu | None = None