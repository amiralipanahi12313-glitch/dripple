"""Event Tracking Router"""

from fastapi import APIRouter, Depends, Request, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from app.database import get_db
from app.services.event_service import EventService

router = APIRouter()


class TrackEventRequest(BaseModel):
    event_type: str = Field(..., min_length=1, max_length=50)
    user_id: Optional[int] = None
    event_data: Optional[Dict[str, Any]] = {}
    session_id: Optional[str] = None
    device_type: Optional[str] = None
    platform: Optional[str] = None
    duration_ms: Optional[int] = None


@router.post("/track")
async def track_event(request: Request, data: TrackEventRequest, db: AsyncSession = Depends(get_db)):
    """Track a single analytics event."""
    event_service = EventService(db)
    try:
        result = await event_service.track(
            event_type=data.event_type,
            user_id=data.user_id,
            event_data=data.event_data,
            session_id=data.session_id,
            device_type=data.device_type,
            platform=data.platform,
            duration_ms=data.duration_ms,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent", "")
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/track/batch")
async def track_batch_events(request: Request, events: List[TrackEventRequest], db: AsyncSession = Depends(get_db)):
    """Track multiple events in batch."""
    event_service = EventService(db)
    results = await event_service.track_batch([e.model_dump() for e in events])
    return {"tracked": len(results), "events": results}


@router.get("/count")
async def get_event_count(
    event_type: Optional[str] = Query(None),
    user_id: Optional[int] = Query(None),
    since_hours: Optional[int] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """Get event count with filters."""
    event_service = EventService(db)
    since = None
    if since_hours:
        since = datetime.now(timezone.utc) - __import__('datetime').timedelta(hours=since_hours)

    count = await event_service.get_event_count(
        event_type=event_type,
        user_id=user_id,
        since=since
    )
    return {"count": count, "event_type": event_type, "user_id": user_id}
