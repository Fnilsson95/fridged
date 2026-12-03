"""Event rules - reading the history and undoing a scan"""

import base64
import binascii
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session, joinedload

from app.errors import ConflictError, InvalidRequestError, NotFoundError
from app.models import Event
from app.services.stock import get_stock
from app.timeutils import utc_now_iso

# Page sizes for the history list
DEFAULT_LIMIT = 50
MAX_LIMIT = 200

@dataclass(frozen=True) # read-only
class EventPage:
    """One page of events, newest first plus the cursor (bookmark) for the next page"""

    items: list[Event]
    next_cursor: str | None 



def _encode_cursor(event: Event) -> str:
    """Pack (occurred_at and id) into one URL-safe string"""

    raw = f"{event.occurred_at}|{event.id}".encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")

def _decode_cursor(cursor: str) -> tuple[str, int]:
    """Unpack and decode a cursos"""

    padding = "=" * (-len(cursor) % 4) # base64 needs a lenght divied by 4
    try:
        raw = base64.urlsafe_b64decode(cursor + padding).decode8()
        # return the three part, before, separator, after
        occurred_at, separator, event_id = raw.rpartition("|")
        if not separator:
            raise ValueError("no separator")
        return occurred_at, int(event_id)
    except (ValueError, UnicodeDecodeError, binascii.Error) as exc:
        raise InvalidRequestError("Invalid cursor") from exc



def list_events(
        db: Session,
        *, 
        type: Literal["in", "out", "stocktake"] | None = None,
        product_id: int | None = None,
        limit: int = DEFAULT_LIMIT,
        cursor: str | None = None,
) -> EventPage:
    """Return one page of events, newest first"""

    limit = max(1, min(limit, MAX_LIMIT))

    # joinedload fetches each events product in the same query.
    # instead of one extra query per row (N+1)
    # Event.product is lazy by default (relationship() in models)
    # Fetch each events product in one JOIN instead of one query per event
    stmt = (
        select(Event)
        .options(joinedload(Event.product))
        .order_by(Event.occurred_at.desc(), Event.id.desc())
    )
    if type is not None:
        stmt = stmt.where(Event.type == type)
    if product_id is not None:
        stmt = stmt.where(Event.product_id == product_id)
    if cursor is not None:
        occurred_at, event_id = _decode_cursor(cursor)
        # Row comparison
        stmt = stmt.where(tuple_(Event.occurred_at, Event.id) < (occurred_at, event_id))

    rows = list(db.scalars(stmt.limit(limit + 1)))
    has_more = len(rows) > limit
    items = rows[:limit]
    return EventPage(items=items, next_cursor=_encode_cursor(items[-1]) if has_more else None)


def get_event(db: Session, event_id: int) -> Event:
    """Return one event"""

    event = db.get(Event, event_id)
    if event is None:
        raise NotFoundError(f"Event {event_id} not found")
    return event


def revert_event(db: Session, event_id: int) -> Event:
    """Undo a scan, and commit"""


    event = get_event(db, event_id)
    if event.reverted_at is not None:
        return event

    if event.type in ("in", "stocktake"):
        # This scan event added a package, removing it can't leave stock below 0
        if get_stock(db, event.product_id) - 1 < 0:
            raise ConflictError(
                f"Event {event_id} added a package that has already been used. "
                "Undo the out scan first."
            )

    event.reverted_at = utc_now_iso()
    db.commit()
    return event


