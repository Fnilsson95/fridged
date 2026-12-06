"""Tests for the time helpers, especially local reporting periods."""

from datetime import UTC, date, datetime, timedelta

import pytest

from app.timeutils import local_today, period_bounds, recent_weeks, to_utc_iso, utc_now_iso


def moment(text: str) -> datetime:
    """A timezone-aware datetime from text like 2026-11-06T18:00:00+01:00."""
    return datetime.fromisoformat(text)


def test_to_utc_iso_converts_to_utc():
    assert to_utc_iso(moment("2026-11-06T18:00:00+01:00")) == "2026-11-06T17:00:00.000+00:00"


def test_to_utc_iso_rejects_naive_datetimes():
    with pytest.raises(ValueError):
        to_utc_iso(datetime(2026, 11, 6, 18, 0))


def test_utc_now_iso_has_the_fixed_format():
    value = utc_now_iso()
    assert datetime.fromisoformat(value).tzinfo == UTC
    assert value.endswith("+00:00")
    assert len(value.split(".")[1]) == len("123+00:00")


def test_local_date_can_differ_from_the_utc_date():
    """23:30 UTC is already the next day in Stockholm."""
    assert local_today(moment("2026-11-06T23:30:00+00:00")) == date(2026, 11, 7)


def test_week_runs_monday_to_monday():
    # 2026-11-06 is a Friday; its week starts Monday the 2nd.
    start, end = period_bounds("week", now=moment("2026-11-06T18:00:00+01:00"))

    assert start == "2026-11-01T23:00:00.000+00:00"  # Mon 2 Nov 00:00 local
    assert end == "2026-11-08T23:00:00.000+00:00"  # Mon 9 Nov 00:00 local


def test_monday_itself_belongs_to_the_week_it_starts():
    monday = moment("2026-11-02T00:00:00+01:00")
    assert period_bounds("week", now=monday)[0] == "2026-11-01T23:00:00.000+00:00"


def test_previous_week():
    start, end = period_bounds("week", now=moment("2026-11-06T18:00:00+01:00"), offset=-1)

    # Mon 26 Oct 00:00 local, after the clock change
    assert start == "2026-10-25T23:00:00.000+00:00"
    assert end == "2026-11-01T23:00:00.000+00:00"  # runs into this week's start


@pytest.mark.parametrize(
    ("inside_the_week", "hours"),
    [
        ("2026-10-21T12:00:00+02:00", 169),  # clocks go back on Sun 25 Oct 2026
        ("2027-03-24T12:00:00+01:00", 167),  # clocks go forward on Sun 28 Mar 2027
    ],
    ids=["autumn", "spring"],
)
def test_a_week_with_a_clock_change_is_not_168_hours(inside_the_week, hours):
    """Each boundary gets its own UTC offset, so the week keeps its real length."""
    start, end = period_bounds("week", now=moment(inside_the_week))

    length = datetime.fromisoformat(end) - datetime.fromisoformat(start)
    assert length == timedelta(hours=hours)


def test_weeks_tile_without_gaps():
    """Every week ends exactly where the next one starts."""
    weeks = recent_weeks(6, now=moment("2026-11-06T18:00:00+01:00"))

    for (_, _, end), (_, next_start, _) in zip(weeks, weeks[1:], strict=False):
        assert end == next_start


def test_recent_weeks_is_oldest_first_and_ends_with_this_week():
    weeks = recent_weeks(3, now=moment("2026-11-06T18:00:00+01:00"))

    assert [monday for monday, _, _ in weeks] == [
        date(2026, 10, 19),
        date(2026, 10, 26),
        date(2026, 11, 2),
    ]


def test_month_runs_from_the_first_to_the_first():
    start, end = period_bounds("month", now=moment("2026-11-06T18:00:00+01:00"))

    assert start == "2026-10-31T23:00:00.000+00:00"  # 1 Nov 00:00 local
    assert end == "2026-11-30T23:00:00.000+00:00"  # 1 Dec 00:00 local


def test_previous_month_crosses_the_year():
    start, end = period_bounds("month", now=moment("2027-01-15T12:00:00+01:00"), offset=-1)

    assert start == "2026-11-30T23:00:00.000+00:00"  # 1 Dec 2026
    assert end == "2026-12-31T23:00:00.000+00:00"  # 1 Jan 2027


def test_december_ends_at_new_year():
    _, end = period_bounds("month", now=moment("2026-12-15T12:00:00+01:00"))
    assert end == "2026-12-31T23:00:00.000+00:00"
