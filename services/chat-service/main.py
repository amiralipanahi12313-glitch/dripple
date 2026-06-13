from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Depends, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, Text, ForeignKey,
    select, desc, and_, or_, func, update
)
from datetime import datetime, timezone
from typing import Optional, List, Dict
import json
import asyncio
import os

app = FastAPI(title="Chat Service", version="1.0.0")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://dripple:dripple_secret@postgres:5432/dripple"
)

engine = create_async_engine(DATABASE_URL, echo=False)
async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
Base = declarative_base()

# ========================
# Models
# ========================
class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    sender_id = Column(Integer, nullable=False, index=True)
    receiver_id = Column(Integer, nullable=False, index=True)
    text = Column(Text, default="")
    media_url = Column(String(500), default="")
    media_type = Column(String(20), default="")
    is_voice = Column(Boolean, default=False)
    is_read = Column(Boolean, default=False, index=True)
    is_deleted = Column(Boolean, default=False)
    deleted_for_everyone = Column(Boolean, default=False)
    read_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)

class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True)
    user1_id = Column(Integer, nullable=False, index=True)
    user2_id = Column(Integer, nullable=False, index=True)
    last_message = Column(Text, default="")
    last_message_time = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    unread_count_user1 = Column(Integer, default=0)
    unread_count_user2 = Column(Integer, default=0)

class TypingStatus(Base):
    __tablename__ = "typing_status"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False, index=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id"), nullable=False)
    is_typing = Column(Boolean, default=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

# ========================
# Schemas
# ========================
class MessageResponse(BaseModel):
    id: int
    sender_id: int
    receiver_id: int
    text: str
    media_url: Optional[str] = None
    media_type: Optional[str] = None
    is_voice: bool
    is_read: bool
    is_deleted: bool
    deleted_for_everyone: bool
    created_at: str
    read_at: Optional[str] = None

class ConversationResponse(BaseModel):
    id: int
    user_id: int
    other_user_id: int
    last_message: str
    last_message_time: str
    unread_count: int
    online: bool = False
    typing: bool = False

# ========================
# WebSocket Manager
# ========================
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[int, WebSocket] = {}
        self.user_status: Dict[int, bool] = {}

    async def connect(self, user_id: int, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[user_id] = websocket
        self.user_status[user_id] = True
        await self.broadcast_online_status(user_id, True)

    def disconnect(self, user_id: int):
        if user_id in self.active_connections:
            del self.active_connections[user_id]
        self.user_status[user_id] = False

    def is_online(self, user_id: int) -> bool:
        return self.user_status.get(user_id, False)

    async def send_message(self, user_id: int, data: dict):
        if user_id in self.active_connections:
            await self.active_connections[user_id].send_json(data)

    async def broadcast_online_status(self, user_id: int, online: bool):
        status_data = {
            "type": "online_status",
            "user_id": user_id,
            "online": online
        }
        for uid, ws in self.active_connections.items():
            if uid != user_id:
                await ws.send_json(status_data)

    async def send_typing_indicator(self, sender_id: int, receiver_id: int, is_typing: bool):
        if receiver_id in self.active_connections:
            await self.active_connections[receiver_id].send_json({
                "type": "typing",
                "user_id": sender_id,
                "is_typing": is_typing
            })

manager = ConnectionManager()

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
# Helper Functions
# ========================
async def get_or_create_conversation(db: AsyncSession, user1: int, user2: int) -> Conversation:
    """Find or create a conversation between two users"""
    result = await db.execute(
        select(Conversation).where(
            or_(
                and_(Conversation.user1_id == user1, Conversation.user2_id == user2),
                and_(Conversation.user1_id == user2, Conversation.user2_id == user1)
            )
        )
    )
    conv = result.scalar_one_or_none()

    if not conv:
        conv = Conversation(user1_id=min(user1, user2), user2_id=max(user1, user2))
        db.add(conv)
        await db.flush()
        await db.refresh(conv)

    return conv

async def update_conversation_last_message(db: AsyncSession, conv: Conversation, text: str, sender_id: int):
    """Update conversation's last message and unread count"""
    conv.last_message = text[:100]
    conv.last_message_time = datetime.now(timezone.utc)

    if sender_id == conv.user1_id:
        conv.unread_count_user2 += 1
    else:
        conv.unread_count_user1 += 1

    await db.flush()

async def reset_unread_count(db: AsyncSession, conv: Conversation, user_id: int):
    """Reset unread count when user opens conversation"""
    if user_id == conv.user1_id:
        conv.unread_count_user1 = 0
    else:
        conv.unread_count_user2 = 0
    await db.flush()

async def mark_messages_as_read(db: AsyncSession, user_id: int, other_user_id: int):
    """Mark all messages from other_user as read"""
    now = datetime.now(timezone.utc)
    await db.execute(
        update(Message)
        .where(
            and_(
                Message.receiver_id == user_id,
                Message.sender_id == other_user_id,
                Message.is_read == False
            )
        )
        .values(is_read=True, read_at=now)
    )
    await db.flush()

# ========================
# WebSocket Endpoint
# ========================
@app.websocket("/ws/{user_id}")
async def websocket_chat(websocket: WebSocket, user_id: int):
    """Main WebSocket connection for real-time chat"""
    await manager.connect(user_id, websocket)

    try:
        while True:
            data = await websocket.receive_json()
            event_type = data.get("type")

            if event_type == "message":
                await handle_chat_message(user_id, data)

            elif event_type == "typing":
                await handle_typing(user_id, data)

            elif event_type == "read_receipt":
                await handle_read_receipt(user_id, data)

            elif event_type == "delete_message":
                await handle_delete_message(user_id, data)

            elif event_type == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        manager.disconnect(user_id)
    except Exception:
        manager.disconnect(user_id)

async def handle_chat_message(sender_id: int, data: dict):
    """Handle incoming chat message"""
    receiver_id = data.get("receiver_id")
    text = data.get("text", "")
    media_url = data.get("media_url", "")
    media_type = data.get("media_type", "")
    is_voice = data.get("is_voice", False)

    async with async_session() as db:
        # Get or create conversation
        conv = await get_or_create_conversation(db, sender_id, receiver_id)

        # Save message
        message = Message(
            sender_id=sender_id,
            receiver_id=receiver_id,
            text=text,
            media_url=media_url,
            media_type=media_type,
            is_voice=is_voice
        )
        db.add(message)
        await db.flush()
        await db.refresh(message)

        # Update conversation
        await update_conversation_last_message(db, conv, text or "[Media]", sender_id)
        await db.commit()

        # Build response
        msg_response = {
            "type": "message",
            "id": message.id,
            "sender_id": message.sender_id,
            "receiver_id": message.receiver_id,
            "text": message.text,
            "media_url": message.media_url,
            "media_type": message.media_type,
            "is_voice": message.is_voice,
            "created_at": message.created_at.isoformat()
        }

        # Send to receiver (if online)
        await manager.send_message(receiver_id, msg_response)

        # Send confirmation to sender
        await manager.send_message(sender_id, {
            "type": "message_sent",
            "id": message.id,
            "status": "sent",
            "created_at": message.created_at.isoformat()
        })

async def handle_typing(user_id: int, data: dict):
    """Handle typing indicator"""
    receiver_id = data.get("receiver_id")
    is_typing = data.get("is_typing", False)
    await manager.send_typing_indicator(user_id, receiver_id, is_typing)

async def handle_read_receipt(user_id: int, data: dict):
    """Handle read receipt"""
    other_user_id = data.get("other_user_id")
    async with async_session() as db:
        conv = await get_or_create_conversation(db, user_id, other_user_id)
        await reset_unread_count(db, conv, user_id)
        await mark_messages_as_read(db, user_id, other_user_id)
        await db.commit()

    # Notify other user
    if manager.is_online(other_user_id):
        await manager.send_message(other_user_id, {
            "type": "read_receipt",
            "user_id": user_id,
            "read_at": datetime.now(timezone.utc).isoformat()
        })

async def handle_delete_message(user_id: int, data: dict):
    """Handle delete message (for everyone)"""
    message_id = data.get("message_id")
    async with async_session() as db:
        result = await db.execute(
            select(Message).where(
                and_(Message.id == message_id, Message.sender_id == user_id)
            )
        )
        message = result.scalar_one_or_none()

        if message:
            message.deleted_for_everyone = True
            message.text = "[deleted]"
            message.media_url = ""
            await db.commit()

            # Notify both users
            delete_notification = {
                "type": "message_deleted",
                "message_id": message_id,
                "deleted_at": datetime.now(timezone.utc).isoformat()
            }
            await manager.send_message(message.sender_id, delete_notification)
            await manager.send_message(message.receiver_id, delete_notification)

# ========================
# REST Endpoints
# ========================
@app.get("/conversations/{user_id}", response_model=List[ConversationResponse])
async def get_conversations(
    user_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=50),
    db: AsyncSession = Depends(get_db)
):
    """Get all conversations for a user"""
    offset = (page - 1) * limit

    result = await db.execute(
        select(Conversation)
        .where(
            or_(
                Conversation.user1_id == user_id,
                Conversation.user2_id == user_id
            )
        )
        .order_by(desc(Conversation.last_message_time))
        .limit(limit)
        .offset(offset)
    )
    conversations = result.scalars().all()

    response = []
    for conv in conversations:
        other_user_id = conv.user2_id if conv.user1_id == user_id else conv.user1_id
        unread = conv.unread_count_user1 if user_id == conv.user1_id else conv.unread_count_user2

        response.append(ConversationResponse(
            id=conv.id,
            user_id=user_id,
            other_user_id=other_user_id,
            last_message=conv.last_message,
            last_message_time=conv.last_message_time.isoformat(),
            unread_count=unread,
            online=manager.is_online(other_user_id),
            typing=False
        ))

    return response

@app.get("/messages/{user_id}/{other_user_id}", response_model=List[MessageResponse])
async def get_messages(
    user_id: int,
    other_user_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    """Get messages between two users"""
    offset = (page - 1) * limit

    result = await db.execute(
        select(Message)
        .where(
            or_(
                and_(Message.sender_id == user_id, Message.receiver_id == other_user_id),
                and_(Message.sender_id == other_user_id, Message.receiver_id == user_id)
            )
        )
        .order_by(desc(Message.created_at))
        .limit(limit)
        .offset(offset)
    )
    messages = result.scalars().all()

    # Mark as read when fetching messages
    conv = await get_or_create_conversation(db, user_id, other_user_id)
    await reset_unread_count(db, conv, user_id)
    await mark_messages_as_read(db, user_id, other_user_id)

    return [
        MessageResponse(
            id=m.id,
            sender_id=m.sender_id,
            receiver_id=m.receiver_id,
            text=m.text,
            media_url=m.media_url,
            media_type=m.media_type,
            is_voice=m.is_voice,
            is_read=m.is_read,
            is_deleted=m.is_deleted,
            deleted_for_everyone=m.deleted_for_everyone,
            created_at=m.created_at.isoformat(),
            read_at=m.read_at.isoformat() if m.read_at else None
        )
        for m in messages
    ]

@app.get("/online/{user_id}")
async def check_online_status(user_id: int):
    """Check if a user is online"""
    return {"user_id": user_id, "online": manager.is_online(user_id)}

@app.get("/online/batch")
async def get_batch_online_status(user_ids: str = Query(...)):
    """Check online status for multiple users"""
    ids = [int(uid) for uid in user_ids.split(",")]
    return {uid: manager.is_online(uid) for uid in ids}

@app.get("/health")
async def health():
    active_count = len(manager.active_connections)
    return {
        "status": "healthy",
        "service": "chat-service",
        "active_connections": active_count
    }
