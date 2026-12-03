"""Event shapes for API responses"""


from typing import Literal

from pydantic import BaseModel, ConfigDict


class EventProduct(BaseModel):
    """Just enough about the product to render a history row"""

    # Allow building this model straight from SQLAlchemy
    model_config = ConfigDict(from_attributes=True)

    id: int
    barcode: str
    status: Literal["unknown", "known"]
    name: str | None
    brand: str | None

class EventOut(BaseModel):
    """One recorded scan"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    type: Literal["in", "out", "stocktake"]
    # Price at scan time. None while product still unknown. Always None for stocktake
    unit_price_ore: int | None
    # When it was scanned
    occurred_at: str
    received_at: str
    reverted_at: str | None
    product: EventProduct

class EventPage(BaseModel):
    """One page of events, newest first
    
    "next_cursor" is None on the last page. To fetch next page,
    send it back as the "cursor" query parameter
    """

    items: list[EventOut]
    next_cursor: str | None