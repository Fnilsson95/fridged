"""Fill a fridged database with realistic scans, as if a device had made them.

This is a fake *device*, not a database seeder: every scan goes through
"POST /api/scans" exactly as the daemon will, and unknown items are handled
through "PATCH /api/products/{id}" exactly as the website does. So the data
it produces obeys every rule the backend enforces, and the HTTP client here is
the one the daemon needs later. Swapping this script for the real scanner
changes where barcodes come from, nothing else.

Use:
    * python3 tools/fake_scan.py                 # 12 weeks into a local backend
    * python3 tools/fake_scan.py --weeks 4
    * python3 tools/fake_scan.py --seed 7        # a different but repeatable run

Start the backend first, from backend/:
    uv run uvicorn app.main:app --reload

To start over, delete the database and re-run the migrations, from backend/:
    rm -f fridged.db fridged.db-wal fridged.db-shm
    uv run alembic upgrade head

Only the standard library is used, so it runs with any Python 3.11+ and needs
no virtual environment.
"""

from __future__ import annotations

import argparse
import json
import random
import urllib.error
import urllib.request
import uuid
from collections import Counter
from datetime import datetime, time, timedelta
from typing import NamedTuple
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("Europe/Stockholm")
SHOPPING_WEEKDAY = 5  # Saturday; weekday() counts Monday as 0
# Stop using things once the fridge is this empty, so it is never bare and the
# gap between spent and used stays visible.
KEEP_IN_FRIDGE = 6


class Item(NamedTuple):
    """One product the household buys."""

    barcode: str  # the first 12 digits; the check digit is added
    name: str
    brand: str
    size: str
    price_ore: int
    buy_chance: float  # roughly how often it ends up in a weekly shop
    register: bool  # False leaves it in the unknown register


# The catalogue. Only the Coca-Cola number is a real product (the can used to
# test the scanner) the rest are invented but correctly formed GTIN-13s.
# Two items are left unregistered so the Unknown page and the "needs
# attention" banner have something to show.
#
# One scan is one package, in and out, so the stock tracked here matches what
# the backend computes from the events.
CATALOGUE = [
    Item("730123456789", "Mellanmjölk 1,5%", "Arla", "1 l", 1890, 0.95, True),
    Item("730123456790", "Fullkornsbröd", "Pågen", "800 g", 3290, 0.70, True),
    Item("730123456791", "Smör normalsaltat", "Arla", "500 g", 5990, 0.35, True),
    Item("730123456792", "Ägg frigående", "Kronägg", "12-pack", 4490, 0.60, True),
    Item("730123456793", "Kaffe mellanrost", "Gevalia", "450 g", 8900, 0.30, True),
    Item("730123456794", "Kycklingfilé", "Kronfågel", "700 g", 10900, 0.55, True),
    Item("730123456795", "Pasta penne", "Barilla", "500 g", 2490, 0.40, True),
    Item("730123456796", "Krossade tomater", "Mutti", "400 g", 1790, 0.45, True),
    Item("500011269657", "Coca-Cola Zero", "Coca-Cola", "33 cl", 1295, 0.50, True),
    Item("730123456797", "Grekisk yoghurt", "Lindahls", "1 kg", 3990, 0.40, True),
    Item("730123456798", "Riven ost", "Arla", "250 g", 4290, 0.35, False),
    Item("730123456799", "Müsli frukt & nötter", "Start", "750 g", 3690, 0.25, False),
]


def with_check_digit(base: str) -> str:
    """Append the GTIN check digit to 12 digits, making a valid EAN-13."""
    total = sum(
        digit * (3 if position % 2 == 0 else 1)
        for position, digit in enumerate(int(d) for d in reversed(base))
    )
    return base + str((10 - total % 10) % 10)


def request(
    method: str, url: str, payload: dict | None = None
) -> tuple[int, dict | None]:
    """Send one JSON request and return (status, parsed body)."""
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {"Content-Type": "application/json"} if data else {}
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            body = response.read()
            return response.status, json.loads(body) if body else None
    except urllib.error.HTTPError as exc:
        body = exc.read()
        return exc.code, json.loads(body) if body else None
    except urllib.error.URLError as exc:
        raise SystemExit(
            f"Could not reach {url}: {exc.reason}\n"
            "Start the backend first, from backend/:\n"
            "    uv run uvicorn app.main:app --reload"
        ) from exc


class Backend:
    """The few API calls this script makes, and a tally of what came back."""

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.results: Counter[str] = Counter()
        self.event_ids: list[int] = []

    def scan(
        self, barcode: str, mode: str, when: datetime, event_id: str | None = None
    ) -> dict:
        """One scan, exactly as the device will send it."""
        status, body = request(
            "POST",
            f"{self.base_url}/api/scans",
            {
                "barcode": barcode,
                "mode": mode,
                # A fresh UUID per scan. Reusing one is how a retry is detected.
                "client_event_id": event_id or str(uuid.uuid4()),
                "occurred_at": when.isoformat(),
            },
        )
        if status != 200:
            raise SystemExit(f"Scan rejected ({status}): {body}")
        self.results[body["result"]] += 1
        if body["event_id"] is not None:
            self.event_ids.append(body["event_id"])
        return body

    def register(
        self, product_id: int, name: str, brand: str, size: str, price_ore: int
    ) -> None:
        """Give an unknown product its details, as the website's form does."""
        status, body = request(
            "PATCH",
            f"{self.base_url}/api/products/{product_id}",
            {
                "name": name,
                "brand": brand,
                "size_label": size,
                "current_price_ore": price_ore,
            },
        )
        if status != 200:
            raise SystemExit(
                f"Could not register product {product_id} ({status}): {body}"
            )

    def revert(self, event_id: int) -> None:
        status, body = request("POST", f"{self.base_url}/api/events/{event_id}/revert")
        if status != 200:
            raise SystemExit(f"Could not undo event {event_id} ({status}): {body}")

    def product_count(self) -> int:
        status, body = request("GET", f"{self.base_url}/api/products")
        if status != 200:
            raise SystemExit(f"Could not list products ({status}): {body}")
        return len(body)


def at(
    day: datetime, hour: int, minute: int, rng: random.Random, *, ceiling: datetime
) -> datetime:
    """A local timestamp on ``day`` near the given time, never later than ``ceiling``.

    The ceiling matters for the week in progress: its shopping day may still
    be ahead, and a scan dated in the future would count towards a period that
    has not happened yet.
    """
    moment = datetime.combine(day.date(), time(hour, minute), tzinfo=ZONE) + timedelta(
        minutes=rng.randint(-20, 20)
    )
    return min(moment, ceiling - timedelta(minutes=rng.randint(5, 150)))


def seed(backend: Backend, weeks: int, rng: random.Random, today: datetime) -> None:
    """Scan a household's groceries for the past ``weeks`` weeks."""
    # Give every item its check digit once, up front.
    products = [item._replace(barcode=with_check_digit(item.barcode)) for item in CATALOGUE]
    # How many packages the fridge holds, mirroring the backend's own count.
    stock: dict[str, int] = {item.barcode: 0 for item in products}
    known: set[str] = set()
    first_monday = (today - timedelta(weeks=weeks - 1)).date()
    first_monday -= timedelta(days=first_monday.weekday())

    for week in range(weeks):
        monday = datetime.combine(first_monday + timedelta(weeks=week), time(9), tzinfo=ZONE)

        # The very first week starts with a stocktake: what was already in the
        # fridge before any of this was being tracked. It is not spending.
        if week == 0:
            for item in products[:5]:
                body = backend.scan(
                    item.barcode, "stocktake", at(monday, 10, 0, rng, ceiling=today)
                )
                stock[item.barcode] += 1
                _register_if_wanted(backend, body, item, known)

        # The weekly shop, on Saturday afternoon. In the week in progress that
        # day may still be ahead, so the shop happens today instead.
        shopping_day = min(monday + timedelta(days=SHOPPING_WEEKDAY - monday.weekday()), today)
        for item in products:
            if rng.random() > item.buy_chance:
                continue
            body = backend.scan(item.barcode, "in", at(shopping_day, 16, 30, rng, ceiling=today))
            stock[item.barcode] += 1
            _register_if_wanted(backend, body, item, known)

        # Using things during the week: a few items each day.
        for day_offset in range(7):
            day = monday + timedelta(days=day_offset)
            if day > today:
                break
            available = [barcode for barcode, count in stock.items() if count > 0]
            rng.shuffle(available)
            for barcode in available[: rng.randint(0, 3)]:
                if sum(stock.values()) <= KEEP_IN_FRIDGE:
                    break
                backend.scan(
                    barcode, "out", at(day, rng.choice([8, 12, 18]), 0, rng, ceiling=today)
                )
                stock[barcode] -= 1


def _register_if_wanted(
    backend: Backend, body: dict, item: Item, known: set[str]
) -> None:
    """Fill in a product's details the first time it is seen, unless it is
    meant to stay in the unknown register."""
    if (
        item.barcode in known
        or not item.register
        or body["product"]["status"] == "known"
    ):
        return
    backend.register(
        body["product"]["id"], item.name, item.brand, item.size, item.price_ore
    )
    known.add(item.barcode)


def add_edge_cases(backend: Backend, rng: random.Random, today: datetime) -> None:
    """Produce the awkward outcomes a real week contains."""
    yesterday = today - timedelta(days=1)

    # Something scanned out that was never scanned in: the backend records no
    # event and the product lands in the unknown register.
    backend.scan(with_check_digit("730199999999"), "out", at(yesterday, 19, 0, rng, ceiling=today))

    # A scan the device sent twice after a lost reply.
    repeated = str(uuid.uuid4())
    barcode = with_check_digit(CATALOGUE[0].barcode)
    backend.scan(barcode, "in", at(yesterday, 20, 0, rng, ceiling=today), event_id=repeated)
    backend.scan(barcode, "in", at(yesterday, 20, 0, rng, ceiling=today), event_id=repeated)

    # A scan undone with the FT:UNDO card.
    if backend.event_ids:
        backend.revert(backend.event_ids[-1])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--weeks", type=int, default=12, help="how far back to go")
    parser.add_argument(
        "--seed", type=int, default=20261206, help="for repeatable runs"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="add to a database that already has products",
    )
    args = parser.parse_args()

    backend = Backend(args.base_url)
    existing = backend.product_count()
    if existing and not args.force:
        raise SystemExit(
            f"The database already has {existing} products. Delete it and re-run the\n"
            "migrations first (see the top of this file), or pass --force to add anyway."
        )

    rng = random.Random(args.seed)
    today = datetime.now(ZONE)

    seed(backend, max(1, args.weeks), rng, today)
    add_edge_cases(backend, rng, today)

    print(f"Scanned {sum(backend.results.values())} times over {args.weeks} weeks:")
    for result, count in sorted(backend.results.items()):
        print(f"  {result:<13} {count}")
    print(f"\nSee it at {backend.base_url}/docs or open the website.")


if __name__ == "__main__":
    main()
