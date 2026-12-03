"""Event endpoints - history and undo"""

from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.db import DbSession
from app.schemas.events import EventOut, EventPage
from app.services import events as event_service

router = APIRouter(prefix="/api", tags=["events"])


@router.get("/events")
def list_events(
    db: DbSession,
    type: Literal["in", "out", "stocktake"] | None = None,
    product_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=event_service.MAX_LIMIT)] = event_service.DEFAULT_LIMIT,
    cursor: str | None = None,
) -> EventPage:
    """List scans, newest first. All filters are optional"""

    page = event_service.list_events(
        db, type=type, product_id=product_id, limit=limit, cursor=cursor
    )
    return EventPage(
        items=[EventOut.model_validate(event) for event in page.items],
        next_cursor=page.next_cursor,
    )


@router.post("/events/{event_id}/revert")
def revert_event(event_id: int, db: DbSession) -> EventOut:
    """Undo a scan. Undoing already undone changes nothing"""
    return EventOut.model_validate(event_service.revert_event(db, event_id))
