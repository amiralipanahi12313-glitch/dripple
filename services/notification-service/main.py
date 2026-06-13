from fastapi import FastAPI, HTTPException, Depends, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, Text, ForeignKey,
    select, func, desc, and_, update
)
from datetime import datetime, timezone
from typing import Optional, List
import aio_pika
import json
import os

app = FastAPI(title="Notification Service", version="1.0.0")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://dripple:dripple_secret@postgres:5432/dripple"
)
RABBITMQ_URL = os.getenv(
    "RABBITMQ_URL",
    "amqp://dripple:dripple_rabbit@rabbitmq:5672/"
)

engine = create_async_engine(DATABASE_URL, echo=False)
async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
Base = declarative_base()

# ========================
# Models
# ========================
class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False, index=True)
    actor_id = Column(Integer, nullable=False)
    notification_type = Column(String(50), nullable=False, index=True)
    message = Column(Text, nullable=False)
    post_id = Column(Integer, nullable=True)
    comment_id = Column(Integer, nullable=True)
    is_read = Column(Boolean, default=False, index=True)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    read_at = Column(DateTime, nullable=True)

class NotificationSetting(Base):
    __tablename__ = "notification_settings"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False, unique=True, index=True)
    likes_enabled = Column(Boolean, default=True)
    comments_enabled = Column(Boolean, default=True)
    follows_enabled = Column(Boolean, default=True)
    messages_enabled = Column(Boolean, default=True)
    push_enabled = Column(Boolean, default=True)
    email_enabled = Column(Boolean, default=True)
    quiet_hours_start = Column(Integer, nullable=True)
    quiet_hours_end = Column(Integer, nullable=True)

# ========================
# Schemas
# ========================
class NotificationCreate(BaseModel):
    user_id: int
    actor_id: int
    notification_type: str
    message: str
    post_id: Optional[int] = None
    comment_id: Optional[int] = None

class NotificationResponse(BaseModel):
    id: int
    user_id: int
    actor_id: int
    notification_type: str
    message: str
    post_id: Optional[int] = None
    comment_id: Optional[int] = None
    is_read: bool
    created_at: str
    read_at: Optional[str] = None

class NotificationUpdate(BaseModel):
    is_read: Optional[bool] = None
    is_deleted: Optional[bool] = None

class NotificationSettingsUpdate(BaseModel):
    likes_enabled: Optional[bool] = None
    comments_enabled: Optional[bool] = None
    follows_enabled: Optional[bool] = None
    messages_enabled: Optional[bool] = None
    push_enabled: Optional[bool] = None
    email_enabled: Optional[bool] = None
    quiet_hours_start: Optional[int] = None
    quiet_hours_end: Optional[int] = None

class NotificationStats(BaseModel):
    total: int
    unread: int
    by_type: dict

# ========================
# Dependency
# ========================
async def get_db():
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

# ========================
# RabbitMQ Consumer
# ========================
async def consume_notification_events():
    """Background task to consume notification events from RabbitMQ"""
    connection = await aio_pika.connect_robust(RABBITMQ_URL)
    async with connection:
        channel = await connection.channel()

        # Declare queues
        queues = ["like_queue", "comment_queue", "follow_queue", "message_queue"]
        for queue_name in queues:
            queue = await channel.declare_queue(queue_name, durable=True)
            await queue.consume(lambda msg: process_notification_event(msg))

async def process_notification_event(message: aio_pika.IncomingMessage):
    """Process incoming notification event"""
    async with message.process():
        data = json.loads(message.body)
        async with async_session() as db:
            notification = Notification(
                user_id=data["user_id"],
                actor_id=data["actor_id"],
                notification_type=data["type"],
                message=data["message"],
                post_id=data.get("post_id"),
                comment_id=data.get("comment_id")
            )
            db.add(notification)
            await db.commit()

# ========================
# Helper Functions
# ========================
async def can_send_notification(db: AsyncSession, user_id: int, notif_type: str) -> bool:
    """Check if user allows this type of notification"""
    result = await db.execute(
        select(NotificationSetting).where(NotificationSetting.user_id == user_id)
    )
    settings = result.scalar_one_or_none()
    if not settings:
        return True

    type_map = {
        "like": settings.likes_enabled,
        "comment": settings.comments_enabled,
        "follow": settings.follows_enabled,
        "message": settings.messages_enabled
    }
    return type_map.get(notif_type, True)

async def get_unread_count(db: AsyncSession, user_id: int) -> int:
    """Get unread notifications count"""
    result = await db.execute(
        select(func.count()).where(
            and_(
                Notification.user_id == user_id,
                Notification.is_read == False,
                Notification.is_deleted == False
            )
        )
    )
    return result.scalar() or 0

# ========================
# Routes
# ========================

@app.post("/notifications", response_model=NotificationResponse)
async def create_notification(notif_data: NotificationCreate, db: AsyncSession = Depends(get_db)):
    """Create a notification directly"""
    # Check user preferences
    if not await can_send_notification(db, notif_data.user_id, notif_data.notification_type):
        return None

    notification = Notification(
        user_id=notif_data.user_id,
        actor_id=notif_data.actor_id,
        notification_type=notif_data.notification_type,
        message=notif_data.message,
        post_id=notif_data.post_id,
        comment_id=notif_data.comment_id
    )
    db.add(notification)
    await db.flush()
    await db.refresh(notification)

    return NotificationResponse(
        id=notification.id,
        user_id=notification.user_id,
        actor_id=notification.actor_id,
        notification_type=notification.notification_type,
        message=notification.message,
        post_id=notification.post_id,
        comment_id=notification.comment_id,
        is_read=notification.is_read,
        created_at=notification.created_at.isoformat(),
        read_at=None
    )

@app.get("/notifications/{user_id}", response_model=List[NotificationResponse])
async def get_notifications(
    user_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    type_filter: Optional[str] = Query(None, alias="type"),
    unread_only: bool = Query(False),
    db: AsyncSession = Depends(get_db)
):
    """Get notifications for a user with filtering"""
    offset = (page - 1) * limit

    conditions = [
        Notification.user_id == user_id,
        Notification.is_deleted == False
    ]
    if type_filter:
        conditions.append(Notification.notification_type == type_filter)
    if unread_only:
        conditions.append(Notification.is_read == False)

    result = await db.execute(
        select(Notification)
        .where(and_(*conditions))
        .order_by(desc(Notification.created_at))
        .limit(limit)
        .offset(offset)
    )
    notifications = result.scalars().all()

    return [
        NotificationResponse(
            id=n.id,
            user_id=n.user_id,
            actor_id=n.actor_id,
            notification_type=n.notification_type,
            message=n.message,
            post_id=n.post_id,
            comment_id=n.comment_id,
            is_read=n.is_read,
            created_at=n.created_at.isoformat(),
            read_at=n.read_at.isoformat() if n.read_at else None
        )
        for n in notifications
    ]

@app.get("/notifications/{user_id}/stats", response_model=NotificationStats)
async def get_notification_stats(user_id: int, db: AsyncSession = Depends(get_db)):
    """Get notification statistics"""
    # Total
    total_result = await db.execute(
        select(func.count()).where(
            and_(
                Notification.user_id == user_id,
                Notification.is_deleted == False
            )
        )
    )
    total = total_result.scalar() or 0

    # Unread
    unread = await get_unread_count(db, user_id)

    # By type
    type_result = await db.execute(
        select(Notification.notification_type, func.count())
        .where(
            and_(
                Notification.user_id == user_id,
                Notification.is_deleted == False
            )
        )
        .group_by(Notification.notification_type)
    )
    by_type = {row[0]: row[1] for row in type_result.all()}

    return NotificationStats(total=total, unread=unread, by_type=by_type)

@app.put("/notifications/{notification_id}")
async def update_notification(
    notification_id: int,
    update_data: NotificationUpdate,
    user_id: int = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """Mark notification as read or deleted"""
    result = await db.execute(
        select(Notification).where(
            and_(
                Notification.id == notification_id,
                Notification.user_id == user_id
            )
        )
    )
    notification = result.scalar_one_or_none()
    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")

    if update_data.is_read is not None:
        notification.is_read = update_data.is_read
        if update_data.is_read:
            notification.read_at = datetime.now(timezone.utc)

    if update_data.is_deleted is not None:
        notification.is_deleted = update_data.is_deleted

    await db.flush()
    return {"status": "updated"}

@app.post("/notifications/{user_id}/mark-all-read")
async def mark_all_as_read(user_id: int, db: AsyncSession = Depends(get_db)):
    """Mark all notifications as read"""
    await db.execute(
        update(Notification)
        .where(
            and_(
                Notification.user_id == user_id,
                Notification.is_read == False,
                Notification.is_deleted == False
            )
        )
        .values(is_read=True, read_at=datetime.now(timezone.utc))
    )
    await db.flush()
    return {"status": "marked_all_read", "user_id": user_id}

@app.delete("/notifications/{user_id}/clear-all")
async def clear_all_notifications(user_id: int, db: AsyncSession = Depends(get_db)):
    """Soft delete all notifications"""
    await db.execute(
        update(Notification)
        .where(Notification.user_id == user_id)
        .values(is_deleted=True)
    )
    await db.flush()
    return {"status": "cleared"}

@app.get("/notifications/{user_id}/settings")
async def get_notification_settings(user_id: int, db: AsyncSession = Depends(get_db)):
    """Get notification settings for a user"""
    result = await db.execute(
        select(NotificationSetting).where(NotificationSetting.user_id == user_id)
    )
    settings = result.scalar_one_or_none()

    if not settings:
        # Create default settings
        settings = NotificationSetting(user_id=user_id)
        db.add(settings)
        await db.flush()
        await db.refresh(settings)

    return {
        "user_id": settings.user_id,
        "likes_enabled": settings.likes_enabled,
        "comments_enabled": settings.comments_enabled,
        "follows_enabled": settings.follows_enabled,
        "messages_enabled": settings.messages_enabled,
        "push_enabled": settings.push_enabled,
        "email_enabled": settings.email_enabled,
        "quiet_hours_start": settings.quiet_hours_start,
        "quiet_hours_end": settings.quiet_hours_end
    }

@app.put("/notifications/{user_id}/settings")
async def update_notification_settings(
    user_id: int,
    settings_data: NotificationSettingsUpdate,
    db: AsyncSession = Depends(get_db)
):
    """Update notification settings"""
    result = await db.execute(
        select(NotificationSetting).where(NotificationSetting.user_id == user_id)
    )
    settings = result.scalar_one_or_none()

    if not settings:
        settings = NotificationSetting(user_id=user_id)
        db.add(settings)

    # Update provided fields
    update_dict = settings_data.model_dump(exclude_unset=True)
    for field, value in update_dict.items():
        setattr(settings, field, value)

    await db.flush()
    return {"status": "settings_updated"}

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "notification-service"}
