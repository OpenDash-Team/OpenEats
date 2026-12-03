from pydantic import BaseModel, Field

from ..core.identifiers import generate_id


class Driver(BaseModel):
    """A delivery driver. Drivers don't log in, the restaurant owner or an admin assigns them."""

    id: str = Field(default_factory=generate_id, frozen=True)
    name: str
    telephone: str
