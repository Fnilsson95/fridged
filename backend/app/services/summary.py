"""Summary rules - what was spent, what was used, and the gap between them.

    spent = prices on "in" events      (money that went into the fridge)
    used  = prices on "out" events     (money that was consumed)
    gap   = spent - used               (value still sitting there)

Only events that count are included: not undone, and with a price. Stocktake
events never have a price, so the first fill never shows up as spending
"""

from bisect import bisect_right
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import Select, case, func, select
from sqlalchemy.orm import Session

from app.models import Event, Product
from app.timeutils import Period, period_bounds, recent_weeks

# How many products the Home page lists.
TOP_PRODUCTS = 5


@dataclass(frozen=True)
class Totals:
    """Money in and out over one period, in öre."""

    spent_ore: int
    used_ore: int

    @property
    def gap_ore(self) -> int:
        """What was bought but not yet used. Can be negative after a stocktake."""
        return self.spent_ore - self.used_ore


@dataclass(frozen=True)
class TopProduct:
    """One row of the "most spent on" list."""

    product: Product
    spent_ore: int
    scan_count: int


@dataclass(frozen=True)
class WeekTotals:
    """One point on the weekly chart."""

    week_start: date
    spent_ore: int
    used_ore: int


@dataclass(frozen=True)
class Summary:
    """Everything the Home page shows for one period."""

    period: Period
    start: str
    end: str
    current: Totals
    previous: Totals
    unknown_count: int
    top_products: list[TopProduct]


def _in_range(stmt: Select, start: str, end: str) -> Select:
    """Narrow a query to events that count, inside ``[start, end)``."""
    return stmt.where(
        Event.reverted_at.is_(None),  # undone scans never count
        Event.occurred_at >= start,
        Event.occurred_at < end,  # half-open, so periods don't overlap
    )


# A price column that is 0 unless the event is of this type. SUM skips NULLs,
# so an event with no price yet contributes nothing to either total.
def _priced(event_type: str):
    return func.coalesce(func.sum(case((Event.type == event_type, Event.unit_price_ore))), 0)


def _totals(db: Session, start: str, end: str) -> Totals:
    """Spent and used over one range, in one query."""
    spent, used = db.execute(_in_range(select(_priced("in"), _priced("out")), start, end)).one()
    return Totals(spent_ore=spent, used_ore=used)


def get_summary(db: Session, period: Period, *, now: datetime | None = None) -> Summary:
    """Build the Home page summary for the current week or month"""
    start, end = period_bounds(period, now=now)
    previous_start, previous_end = period_bounds(period, now=now, offset=-1)

    return Summary(
        period=period,
        start=start,
        end=end,
        current=_totals(db, start, end),
        previous=_totals(db, previous_start, previous_end),
        unknown_count=db.scalar(
            select(func.count()).select_from(Product).where(Product.status == "unknown")
        ),
        top_products=_top_products(db, start, end),
    )


def _top_products(db: Session, start: str, end: str) -> list[TopProduct]:
    """The products most money went into over one range, biggest first."""
    spent = func.sum(Event.unit_price_ore).label("spent")
    stmt = (
        select(Product, spent, func.count().label("scan_count"))
        .join(Event, Event.product_id == Product.id)
        .where(Event.type == "in", Event.unit_price_ore.is_not(None))
        .group_by(Product.id)
        .order_by(spent.desc(), Product.id)  # id breaks ties, so the order is stable
        .limit(TOP_PRODUCTS)
    )
    return [
        TopProduct(product=product, spent_ore=total, scan_count=count)
        for product, total, count in db.execute(_in_range(stmt, start, end))
    ]


def weekly_totals(db: Session, weeks: int, *, now: datetime | None = None) -> list[WeekTotals]:
    """Spent and used for each of the last weeks, oldest first.

    One query fetches every event in the whole span, and the rows are put into
    their weeks here, because SQLite cant group UTC timestamps by local week.
    """
    windows = recent_weeks(weeks, now=now)
    # The start of every week, plus the final end: n+1 edges for n buckets.
    edges = [start for _, start, _ in windows] + [windows[-1][2]]

    spent = [0] * len(windows)
    used = [0] * len(windows)

    rows = db.execute(
        _in_range(
            select(Event.occurred_at, Event.type, Event.unit_price_ore).where(
                Event.type.in_(("in", "out")),
                Event.unit_price_ore.is_not(None),
            ),
            edges[0],
            edges[-1],
        )
    )
    for occurred_at, event_type, price in rows:
        # bisect finds which pair of edges the timestamp falls between.
        index = bisect_right(edges, occurred_at) - 1
        if event_type == "in":
            spent[index] += price
        else:
            used[index] += price

    return [
        WeekTotals(week_start=monday, spent_ore=spent[i], used_ore=used[i])
        for i, (monday, _, _) in enumerate(windows)
    ]
