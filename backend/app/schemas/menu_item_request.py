from pydantic import BaseModel, ConfigDict, model_validator, Field
from .offer import Offer
from .restricted_diet import RestrictedDiet

class MenuItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1)
    description: str = ""
    suitableForDiet: RestrictedDiet | list[RestrictedDiet]
    offers: Offer | list[Offer]


class MenuItemUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(None, min_length=1)
    description: str | None = None
    suitableForDiet: RestrictedDiet | list[RestrictedDiet] | None = None
    offers: Offer | list[Offer] | None = None

    @model_validator(mode="after")
    def validate_update_fields(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")

        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"'{field}' cannot be null")

        return self