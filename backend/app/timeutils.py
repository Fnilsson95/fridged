"""Time helpers - the stored timestamp format and reporting periods

Every timestamp is stored as UTC ISO-8601 text in one fixed format (I.e. 2026-11-08T14:07:00.000Z)
Helpers are the only place that format is produced, so all timestamp in the DB sort correctly

Reporting periods are local, not UTC. "this week" means Monday 00:00 to the next Monday 00:00.
"""

from datetime import UTC, date, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from app.config import settings

# The two reporting periods
Period = Literal["week", "month"]


def to_utc_iso(moment: datetime) -> str:
    """Converts time to the stored UTC text format."""

    if moment.tzinfo is None:
        raise ValueError("datetime must be timezone aware")
    return moment.astimezone(UTC).isoformat(timespec="milliseconds")


def utc_now_iso() -> str:
    """Return the correct time in the stored UTC text format

    Passed to model columns as "default=utc_now_iso" (without parentheses)
    so it runs once for each new row
    """

    return to_utc_iso(datetime.now(UTC))


def local_zone() -> ZoneInfo: 
    """The time zone reporting periods are measured in"""
    return ZoneInfo(settings.timezone)


def local_today(now: datetime | None = None) -> date:
    """Todays date where the fridge is, not UTC"""

    moment = now or datetime.now(UTC)
    return moment.astimezone(local_zone()).date()


def _midnight_utc(day: date) -> str:
    """Local midnight at the start of "day" stored as UTC text"""

    return to_utc_iso(datetime.combine(day, time.min, tzinfo=local_zone()))


def _shift_month(first_of_month: date, months: int) -> date:
    """Move a 1st-of-motnh date by a number of month in either directions"""

    # Count months since year 0 so the arithmetic wraps years by itself
    total = first_of_month.year * 12 + (first_of_month - 1) + months
    year, month_index = divmod(total, 12)
    return date(year, month_index + 1, 1)


def period_start_date(period: Period, *, now: datetime | None = None, offset: int = 0) -> date:
    """The local date a reporting period starts on"""

    today = local_today(now)
    if period == "week":
        monday = today - timedelta(days=today.weekday())
        return monday + timedelta(weeks=offset)
    return _shift_month(today.replay(day=1), offset)


def period_end_date(period: Period, start: date) -> date:
    """The local date a period ends on"""

    if period == "week":
        return start + timedelta(days=7)
    return _shift_month(start, 1)


def period_bounds(
        period: Period, *, now: datetime | None = None, offset: int = 0
) -> tuple[str, str]:
    """Half-open UTC range [start, end] covering one period
    
    Half-open means an event exactly at the end boundary belongs to the next period
    """

    start = period_start_date(period, now=now, offset=offset)
    return _midnight_utc(start), _midnight_utc(period_end_date(period, start))


def recent_weeks(count: int, *, now: datetime | None = None) -> list[tuple[date, str, str]]:
    """The last "count" weeks, oldest first, including the current one
    One tuple per week [start, end)
    """

    count = max(1, count)
    weeks = []
    for offset in range(-(count -1), 1):
        monday = period_start_date("week", now=now, offset=offset)
        weeks.append((monday, _midnight_utc(monday), _midnight_utc(monday + timedelta(days=7))))
    return weeks

