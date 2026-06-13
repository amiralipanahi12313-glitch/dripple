from fastapi import FastAPI, HTTPException, Depends, Query
from pydantic import BaseModel, EmailStr
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, select, func, and_
from passlib.context import CryptContext
from datetime import datetime, timezone
from typing import Optional, List
import os

app = FastAPI(title="User Service", version="1.0.0")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://dripple:dripple_secret@postgres:5432/dripple"
)

engine = create_async_engine(DATABASE_URL, echo=False)
async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
Base = declarative_base()
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")

# ========================
# Models
# ========================
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String(80), unique=True, nullable=False, index=True)
    email = Column(String(120), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    bio = Column(Text, default="")
    profile_pic = Column(String(500), default="")
    theme_color = Column(String(20), default="#0095f6")
    is_verified = Column(Boolean, default=False)
    is_private = Column(Boolean, default=False)
    is_suspended = Column(Boolean, default=False)
    suspend_reason = Column(String(200), default="")
    email_verified = Column(Boolean, default=False)
    verification_token = Column(String(100), nullable=True)
    verification_timestamp = Column(Integer, nullable=True)
    totp_secret = Column(String(100), nullable=True)
    backup_codes = Column(Text, default="[]")
    known_devices = Column(Text, default="[]")
    wallet_balance = Column(Integer, default=0)
    last_active = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

class UserSession(Base):
    __tablename__ = "user_sessions"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False, index=True)
    session_id = Column(String(100), unique=True, nullable=False)
    ip_address = Column(String(45))
    user_agent = Column(Text)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    expires_at = Column(DateTime, nullable=True)

# ========================
# Schemas
# ========================
class UserCreate(BaseModel):
    username: str
    email: EmailStr
    password: str

class UserLogin(BaseModel):
    username: str
    password: str

class UserUpdate(BaseModel):
    bio: Optional[str] = None
    email: Optional[EmailStr] = None
    theme_color: Optional[str] = None
    is_private: Optional[bool] = None

class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    bio: str
    profile_pic: str
    is_verified: bool
    is_private: bool
    is_suspended: bool
    created_at: str

class TokenResponse(BaseModel):
    user_id: int
    username: str
    token: str = ""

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
# Routes
# ========================
@app.post("/users", response_model=UserResponse)
async def create_user(user_data: UserCreate, db: AsyncSession = Depends(get_db)):
    """Register a new user"""
    result = await db.execute(select(User).where(User.username == user_data.username))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Username already exists")

    result = await db.execute(select(User).where(User.email == user_data.email))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already exists")

    user = User(
        username=user_data.username,
        email=user_data.email,
        password_hash=pwd_context.hash(user_data.password)
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)

    return UserResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        bio=user.bio,
        profile_pic=user.profile_pic,
        is_verified=user.is_verified,
        is_private=user.is_private,
        is_suspended=user.is_suspended,
        created_at=user.created_at.isoformat()
    )

@app.post("/login", response_model=TokenResponse)
async def login(user_data: UserLogin, db: AsyncSession = Depends(get_db)):
    """Authenticate user"""
    result = await db.execute(select(User).where(User.username == user_data.username))
    user = result.scalar_one_or_none()

    if not user or not pwd_context.verify(user_data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if user.is_suspended:
        raise HTTPException(status_code=403, detail=f"Account suspended: {user.suspend_reason}")

    user.last_active = datetime.now(timezone.utc)
    await db.flush()

    return TokenResponse(user_id=user.id, username=user.username)

@app.get("/users/{user_id}", response_model=UserResponse)
async def get_user(user_id: int, db: AsyncSession = Depends(get_db)):
    """Get user by ID"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return UserResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        bio=user.bio,
        profile_pic=user.profile_pic,
        is_verified=user.is_verified,
        is_private=user.is_private,
        is_suspended=user.is_suspended,
        created_at=user.created_at.isoformat()
    )

@app.get("/users/username/{username}", response_model=UserResponse)
async def get_user_by_username(username: str, db: AsyncSession = Depends(get_db)):
    """Get user by username"""
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return UserResponse(
        id=user.id, username=user.username, email=user.email,
        bio=user.bio, profile_pic=user.profile_pic,
        is_verified=user.is_verified, is_private=user.is_private,
        is_suspended=user.is_suspended, created_at=user.created_at.isoformat()
    )

@app.put("/users/{user_id}")
async def update_user(user_id: int, user_data: UserUpdate, db: AsyncSession = Depends(get_db)):
    """Update user profile"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    update_dict = user_data.model_dump(exclude_unset=True)
    for field, value in update_dict.items():
        setattr(user, field, value)
    await db.flush()
    return {"status": "updated"}

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "user-service"}
