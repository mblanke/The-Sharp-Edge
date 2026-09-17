from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class PantryAdd(BaseModel):
    """Names as the cook typed them; each becomes an item under its merge key."""

    names: list[Annotated[str, Field(max_length=200)]] = Field(min_length=1, max_length=400)


class PantryItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    name: str
    added_at: datetime
