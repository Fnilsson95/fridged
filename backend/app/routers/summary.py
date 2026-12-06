"""Summary endpoints - the numbers on the Home page"""

from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.db import DbSession
from app.schemas.products import ProductSummary
from app.schemas.summary import SummaryOut, TopProduct, Totals, WeekPoint
from app.services import summary as summary_service

router = APIRouter(prefix="/api", tags=["summary"])

# Enough weeks for the chart on the Home page, with room to ask for more.
MAX_WEEKS = 53


def _totals(totals: summary_service.Totals) -> Totals:
    return Totals(spent_ore=totals.spent_ore, used_ore=totals.used_ore, gap_ore=totals.gap_ore)


@router.get("/summary")
def get_summary(db: DbSession, period: Literal["week", "month"] = "week") -> SummaryOut:
    """Totals for the current period, the previous one, and the top products."""
    result = summary_service.get_summary(db, period)
    return SummaryOut(
        period=result.period,
        start=result.start,
        end=result.end,
        current=_totals(result.current),
        previous=_totals(result.previous),
        unknown_count=result.unknown_count,
        top_products=[
            TopProduct(
                product=ProductSummary.model_validate(row.product),
                spent_ore=row.spent_ore,
                scan_count=row.scan_count,
            )
            for row in result.top_products
        ],
    )


@router.get("/summary/weekly")
def get_weekly(
    db: DbSession, weeks: Annotated[int, Query(ge=1, le=MAX_WEEKS)] = 12
) -> list[WeekPoint]:
    """Spent and used per week, oldest first, for the chart."""
    return [
        WeekPoint(week_start=week.week_start, spent_ore=week.spent_ore, used_ore=week.used_ore)
        for week in summary_service.weekly_totals(db, weeks)
    ]
