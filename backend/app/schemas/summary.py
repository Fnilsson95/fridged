"""Summary shapes for the Home page"""

from datetime import date
from typing import Literal

from pydantic import BaseModel

from app.schemas.products import ProductSummary


class Totals(BaseModel):
    """Money in, money out, and the difference, over one period."""

    spent_ore: int
    used_ore: int
    gap_ore: int


class TopProduct(BaseModel):
    """One row of the "most spent on" list."""

    product: ProductSummary
    spent_ore: int
    scan_count: int


class SummaryOut(BaseModel):
    """Everything the Home page needs for one period."""

    period: Literal["week", "month"]
    # The period covered, as stored UTC text. End is exclusive.
    start: str
    end: str
    current: Totals
    previous: Totals
    # Items waiting in the unknown register, for the badge.
    unknown_count: int
    top_products: list[TopProduct]


class WeekPoint(BaseModel):
    """One point on the weekly chart."""

    # The local Monday the week starts on.
    week_start: date
    spent_ore: int
    used_ore: int
