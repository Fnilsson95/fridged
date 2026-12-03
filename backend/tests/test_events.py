"""Tests for the event endpoints: history list, paging and undo."""

import pytest
from sqlalchemy import select

from app.models import Event

COKE = "5000112696578"
MILK = "7310865004703"


def history(client, query=""):
    """Fetch one page of history and return the parsed body."""
    response = client.get(f"/api/events?{query}")
    assert response.status_code == 200, response.text
    return response.json()


def test_empty_history(client):
    assert history(client) == {"items": [], "next_cursor": None}


def test_event_carries_its_product(client, scan):
    scan("in", COKE)

    [event] = history(client)["items"]

    assert event["type"] == "in"
    assert event["occurred_at"] == "2026-11-06T17:00:00.000+00:00"
    assert event["reverted_at"] is None
    assert event["product"]["barcode"] == COKE
    assert event["product"]["status"] == "unknown"


def test_newest_first(client, scan):
    scan("in", COKE, occurred_at="2026-11-06T08:00:00+01:00")
    scan("in", MILK, occurred_at="2026-11-06T09:00:00+01:00")
    scan("in", COKE, occurred_at="2026-11-06T07:00:00+01:00")  # arrived late

    times = [event["occurred_at"] for event in history(client)["items"]]

    assert times == sorted(times, reverse=True)


def test_filters(client, scan):
    coke_id = scan("in", COKE)["product"]["id"]
    scan("out", COKE)
    scan("in", MILK)

    assert len(history(client)["items"]) == 3
    assert [e["type"] for e in history(client, "type=out")["items"]] == ["out"]
    assert len(history(client, f"product_id={coke_id}")["items"]) == 2


def test_undone_events_are_still_listed(client, db, scan):
    scan("in", COKE)
    event = db.scalar(select(Event))
    event.reverted_at = "2026-11-06T17:05:00.000+00:00"
    db.commit()

    [listed] = history(client)["items"]
    assert listed["reverted_at"] == "2026-11-06T17:05:00.000+00:00"


def test_paging_walks_through_every_event_once(client, scan):
    for minute in range(5):
        scan("in", COKE, occurred_at=f"2026-11-06T18:0{minute}:00+01:00")

    seen = []
    cursor = None
    pages = 0
    while True:
        query = "limit=2" + (f"&cursor={cursor}" if cursor else "")
        page = history(client, query)
        seen.extend(event["id"] for event in page["items"])
        pages += 1
        cursor = page["next_cursor"]
        if cursor is None:
            break

    assert pages == 3  # 2 + 2 + 1
    assert len(seen) == len(set(seen)) == 5  # every event once, none repeated


def test_new_scans_do_not_disturb_paging(client, scan):
    """A cursor means "older than this event", so later scans can't shift a page."""
    for minute in range(4):
        scan("in", COKE, occurred_at=f"2026-11-06T18:0{minute}:00+01:00")

    first = history(client, "limit=2")
    scan("in", MILK, occurred_at="2026-11-06T19:00:00+01:00")  # newest of all
    second = history(client, f"limit=2&cursor={first['next_cursor']}")

    ids = [e["id"] for e in first["items"] + second["items"]]
    assert len(ids) == len(set(ids))  # no duplicates despite the new scan


def test_last_page_has_no_cursor(client, scan):
    scan("in", COKE)
    assert history(client, "limit=50")["next_cursor"] is None


@pytest.mark.parametrize("cursor", ["nonsense", "!!!", "YWJj"], ids=["text", "symbols", "base64"])
def test_invalid_cursor_is_rejected(client, scan, cursor):
    scan("in", COKE)
    assert client.get(f"/api/events?cursor={cursor}").status_code == 422


@pytest.mark.parametrize("limit", [0, 201, -1], ids=["zero", "too-big", "negative"])
def test_invalid_limit_is_rejected(client, limit):
    assert client.get(f"/api/events?limit={limit}").status_code == 422


def test_undoing_an_out_puts_the_package_back(client, scan):
    scan("in", COKE)
    out = scan("out", COKE)
    assert out["stock"] == 0

    response = client.post(f"/api/events/{out['event_id']}/revert")

    assert response.status_code == 200
    assert response.json()["reverted_at"] is not None
    [product] = client.get("/api/products").json()
    assert product["stock"] == 1


def test_undoing_an_in_lowers_stock(client, scan):
    first = scan("in", COKE)
    scan("in", COKE)

    client.post(f"/api/events/{first['event_id']}/revert")

    [product] = client.get("/api/products").json()
    assert product["stock"] == 1


def test_cannot_undo_an_in_whose_package_was_used(client, scan):
    put_in = scan("in", COKE)
    scan("out", COKE)  # stock is now 0

    response = client.post(f"/api/events/{put_in['event_id']}/revert")

    assert response.status_code == 409
    assert "already been used" in response.json()["detail"]
    [product] = client.get("/api/products").json()
    assert product["stock"] == 0  # nothing changed


def test_undo_in_the_right_order_works(client, scan):
    put_in = scan("in", COKE)
    used = scan("out", COKE)

    assert client.post(f"/api/events/{used['event_id']}/revert").status_code == 200
    assert client.post(f"/api/events/{put_in['event_id']}/revert").status_code == 200

    [product] = client.get("/api/products").json()
    assert product["stock"] == 0


def test_undoing_twice_is_harmless(client, scan):
    event_id = scan("in", COKE)["event_id"]

    first = client.post(f"/api/events/{event_id}/revert").json()
    second = client.post(f"/api/events/{event_id}/revert").json()

    assert second["reverted_at"] == first["reverted_at"]  # unchanged, not an error


def test_undone_scans_leave_the_totals_alone(client, db, scan):
    """An undone in scan must not count as spending."""
    product_id = scan("in", COKE)["product"]["id"]
    event_id = scan("in", COKE)["event_id"]
    client.patch(
        f"/api/products/{product_id}",
        json={"name": "Coca-Cola Zero", "brand": "Coca-Cola", "current_price_ore": 1250},
    )

    client.post(f"/api/events/{event_id}/revert")

    # The price stays on the row: the event is undone, not rewritten.
    event = db.get(Event, event_id)
    db.refresh(event)
    assert event.unit_price_ore == 1250
    assert event.reverted_at is not None
    [product] = client.get("/api/products").json()
    assert product["stock"] == 1
    assert product["scan_count"] == 1


def test_revert_missing_event_is_404(client):
    assert client.post("/api/events/999/revert").status_code == 404
