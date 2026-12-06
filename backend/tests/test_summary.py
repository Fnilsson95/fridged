"""Tests for the summary service and endpoints"""

from datetime import date, datetime
from uuid import uuid4

import pytest

from app.models import Event, Product
from app.services.summary import get_summary, weekly_totals
from app.timeutils import to_utc_iso, utc_now_iso

# A Friday. Its week is Mon 2 Nov to Mon 9 Nov 2026; its month is November.
NOW = datetime.fromisoformat("2026-11-06T18:00:00+01:00")


def make_product(db, barcode, price=1250, name="Milk"):
    product = Product(
        barcode=barcode, status="known", name=name, brand="Arla", current_price_ore=price
    )
    db.add(product)
    db.flush()
    return product


def add(db, product, type_, local_time, *, price=1250, reverted=False):
    """Record an event at a local time like 2026-11-04T12:00:00+01:00."""
    db.add(
        Event(
            client_event_id=str(uuid4()),
            product_id=product.id,
            type=type_,
            unit_price_ore=price,
            occurred_at=to_utc_iso(datetime.fromisoformat(local_time)),
            reverted_at=utc_now_iso() if reverted else None,
        )
    )
    db.flush()


def test_empty_database_is_all_zeros(db):
    result = get_summary(db, "week", now=NOW)

    assert result.current.spent_ore == 0
    assert result.current.used_ore == 0
    assert result.current.gap_ore == 0
    assert result.top_products == []


def test_spent_used_and_gap(db):
    milk = make_product(db, "7310865004703")
    add(db, milk, "in", "2026-11-03T10:00:00+01:00")
    add(db, milk, "in", "2026-11-04T10:00:00+01:00")
    add(db, milk, "out", "2026-11-05T08:00:00+01:00")

    result = get_summary(db, "week", now=NOW)

    assert result.current.spent_ore == 2500
    assert result.current.used_ore == 1250
    assert result.current.gap_ore == 1250


@pytest.mark.parametrize(
    ("when", "counts"),
    [
        ("2026-11-02T00:00:00+01:00", True),  # the first instant of the week
        ("2026-11-08T23:59:59+01:00", True),  # the last instant
        ("2026-11-01T23:59:59+01:00", False),  # one second before
        ("2026-11-09T00:00:00+01:00", False),  # the next week's first instant
    ],
    ids=["first-instant", "last-instant", "just-before", "next-week"],
)
def test_the_period_is_half_open(db, when, counts):
    milk = make_product(db, "7310865004703")
    add(db, milk, "in", when)

    result = get_summary(db, "week", now=NOW)

    assert result.current.spent_ore == (1250 if counts else 0)


def test_undone_scans_do_not_count(db):
    milk = make_product(db, "7310865004703")
    add(db, milk, "in", "2026-11-03T10:00:00+01:00")
    add(db, milk, "in", "2026-11-03T11:00:00+01:00", reverted=True)

    assert get_summary(db, "week", now=NOW).current.spent_ore == 1250


def test_unpriced_scans_do_not_count(db):
    unknown = Product(barcode="5000112696578")
    db.add(unknown)
    db.flush()
    add(db, unknown, "in", "2026-11-03T10:00:00+01:00", price=None)

    assert get_summary(db, "week", now=NOW).current.spent_ore == 0


def test_stocktake_is_not_spending(db):
    milk = make_product(db, "7310865004703")
    add(db, milk, "stocktake", "2026-11-03T10:00:00+01:00", price=None)

    result = get_summary(db, "week", now=NOW)

    assert result.current.spent_ore == 0
    assert result.current.used_ore == 0


def test_previous_period_is_the_whole_previous_week(db):
    milk = make_product(db, "7310865004703")
    add(db, milk, "in", "2026-10-28T10:00:00+01:00")  # last week
    add(db, milk, "in", "2026-11-03T10:00:00+01:00")  # this week

    result = get_summary(db, "week", now=NOW)

    assert result.current.spent_ore == 1250
    assert result.previous.spent_ore == 1250


def test_month_covers_the_whole_month(db):
    milk = make_product(db, "7310865004703")
    add(db, milk, "in", "2026-11-01T10:00:00+01:00")  # outside this week
    add(db, milk, "in", "2026-11-03T10:00:00+01:00")
    add(db, milk, "in", "2026-10-31T10:00:00+01:00")  # previous month

    result = get_summary(db, "month", now=NOW)

    assert result.current.spent_ore == 2500
    assert result.previous.spent_ore == 1250


def test_unknown_count(db):
    db.add(Product(barcode="5000112696578"))
    db.add(Product(barcode="1111111111116"))
    make_product(db, "7310865004703")
    db.flush()

    assert get_summary(db, "week", now=NOW).unknown_count == 2


def test_top_products_are_ordered_by_money_spent(db):
    milk = make_product(db, "7310865004703", price=1250, name="Milk")
    coffee = make_product(db, "7311070000001", price=8900, name="Coffee")
    add(db, milk, "in", "2026-11-03T10:00:00+01:00", price=1250)
    add(db, milk, "in", "2026-11-04T10:00:00+01:00", price=1250)
    add(db, coffee, "in", "2026-11-03T10:00:00+01:00", price=8900)

    top = get_summary(db, "week", now=NOW).top_products

    assert [row.product.name for row in top] == ["Coffee", "Milk"]
    assert [row.spent_ore for row in top] == [8900, 2500]
    assert [row.scan_count for row in top] == [1, 2]


def test_top_products_is_capped_at_five(db):
    for index in range(7):
        product = make_product(db, f"111111111111{index}", price=100 * (index + 1))
        add(db, product, "in", "2026-11-03T10:00:00+01:00", price=100 * (index + 1))

    top = get_summary(db, "week", now=NOW).top_products

    assert len(top) == 5
    assert [row.spent_ore for row in top] == [700, 600, 500, 400, 300]


def test_top_products_ignores_out_scans_and_other_periods(db):
    milk = make_product(db, "7310865004703")
    add(db, milk, "out", "2026-11-03T10:00:00+01:00")
    add(db, milk, "in", "2026-10-28T10:00:00+01:00")  # last week

    assert get_summary(db, "week", now=NOW).top_products == []


def test_weekly_series_has_one_entry_per_week_oldest_first(db):
    series = weekly_totals(db, 12, now=NOW)

    assert len(series) == 12
    assert series[-1].week_start == date(2026, 11, 2)  # the current week is last
    assert series[0].week_start == date(2026, 8, 17)
    assert all(week.spent_ore == 0 for week in series)  # empty weeks are still listed


def test_weekly_series_puts_each_scan_in_its_own_week(db):
    milk = make_product(db, "7310865004703")
    add(db, milk, "in", "2026-11-03T10:00:00+01:00")  # this week
    add(db, milk, "out", "2026-11-04T10:00:00+01:00")  # this week
    add(db, milk, "in", "2026-10-28T10:00:00+01:00")  # last week
    add(db, milk, "in", "2026-10-20T10:00:00+02:00")  # two weeks ago, before the clock change

    series = {week.week_start: week for week in weekly_totals(db, 4, now=NOW)}

    assert series[date(2026, 11, 2)].spent_ore == 1250
    assert series[date(2026, 11, 2)].used_ore == 1250
    assert series[date(2026, 10, 26)].spent_ore == 1250
    assert series[date(2026, 10, 19)].spent_ore == 1250


def test_weekly_series_ignores_scans_outside_the_span(db):
    milk = make_product(db, "7310865004703")
    add(db, milk, "in", "2026-10-20T10:00:00+02:00")  # three weeks back

    series = weekly_totals(db, 2, now=NOW)

    assert sum(week.spent_ore for week in series) == 0


def test_summary_endpoint(client, db):
    milk = make_product(db, "7310865004703")
    db.add(
        Event(
            client_event_id=str(uuid4()),
            product_id=milk.id,
            type="in",
            unit_price_ore=1250,
            occurred_at=utc_now_iso(),  # right now, so it lands in the current week
        )
    )
    db.commit()

    body = client.get("/api/summary").json()

    assert body["period"] == "week"
    assert body["current"]["spent_ore"] == 1250
    assert body["current"]["gap_ore"] == 1250
    assert body["previous"]["spent_ore"] == 0
    assert body["unknown_count"] == 0
    assert body["top_products"][0]["product"]["name"] == "Milk"
    assert body["start"] < body["end"]


def test_summary_endpoint_accepts_month(client):
    assert client.get("/api/summary?period=month").json()["period"] == "month"


def test_summary_endpoint_rejects_other_periods(client):
    assert client.get("/api/summary?period=year").status_code == 422


def test_weekly_endpoint(client):
    body = client.get("/api/summary/weekly?weeks=4").json()

    assert len(body) == 4
    assert body[0]["week_start"] < body[-1]["week_start"]
    assert set(body[0]) == {"week_start", "spent_ore", "used_ore"}


def test_weekly_endpoint_defaults_to_twelve_weeks(client):
    assert len(client.get("/api/summary/weekly").json()) == 12


@pytest.mark.parametrize("weeks", [0, -1, 54], ids=["zero", "negative", "too-many"])
def test_weekly_endpoint_rejects_bad_counts(client, weeks):
    assert client.get(f"/api/summary/weekly?weeks={weeks}").status_code == 422
