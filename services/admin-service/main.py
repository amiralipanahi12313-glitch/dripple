from fastapi import FastAPI, HTTPException, Depends, Query
from pydantic import BaseModel, EmailStr
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, Text, Float, ForeignKey,
    select, func, desc, and_, or_, update, delete
)
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
import os

app = FastAPI(title="Admin Service", version="1.0.0")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://dripple:dripple_secret@postgres:5432/dripple"
)

engine = create_async_engine(DATABASE_URL, echo=False)
async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
Base = declarative_base()

# ========================
# Admin Models
# ========================
class AdminUser(Base):
    __tablename__ = "admin_users"

    id = Column(Integer, primary_key=True)
    username = Column(String(80), unique=True, nullable=False)
    email = Column(String(120), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), default="moderator")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_login = Column(DateTime, nullable=True)

class AdminAction(Base):
    __tablename__ = "admin_actions"

    id = Column(Integer, primary_key=True)
    admin_id = Column(Integer, nullable=False)
    action_type = Column(String(50), nullable=False)
    target_type = Column(String(50), nullable=False)
    target_id = Column(Integer, nullable=False)
    reason = Column(Text, default="")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

# ========================
# Schemas
# ========================
class DashboardStats(BaseModel):
    total_users: int
    total_posts: int
    total_comments: int
    total_reports: int
    active_users_24h: int
    new_users_24h: int
    new_posts_24h: int
    total_likes: int

class UserManagementResponse(BaseModel):
    users: List[Dict[str, Any]]
    total: int
    page: int
    limit: int

class PostManagementResponse(BaseModel):
    posts: List[Dict[str, Any]]
    total: int
    page: int
    limit: int

class ReportManagementResponse(BaseModel):
    reports: List[Dict[str, Any]]
    total: int
    page: int
    limit: int

class AdminActionResponse(BaseModel):
    id: int
    admin_id: int
    action_type: str
    target_type: str
    target_id: int
    reason: str
    created_at: str

class SystemHealthResponse(BaseModel):
    database: str
    redis: str
    elasticsearch: str
    rabbitmq: str
    minio: str
    uptime_seconds: int

# ========================
# Dependency
# ========================
async def get_db():
    async with async_session() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

# ========================
# Helper Functions
# ========================
async def log_admin_action(db: AsyncSession, admin_id: int, action_type: str, target_type: str, target_id: int, reason: str = ""):
    """Log all admin actions for audit trail"""
    action = AdminAction(
        admin_id=admin_id,
        action_type=action_type,
        target_type=target_type,
        target_id=target_id,
        reason=reason
    )
    db.add(action)
    await db.flush()

async def get_count(db: AsyncSession, table: str, condition: Optional[str] = None) -> int:
    """Generic counter with optional condition"""
    from sqlalchemy import text
    query = f"SELECT COUNT(*) FROM {table}"
    if condition:
        query += f" WHERE {condition}"
    result = await db.execute(text(query))
    return result.scalar() or 0

# ========================
# Routes
# ========================

@app.get("/dashboard", response_model=DashboardStats)
async def get_dashboard_stats(db: AsyncSession = Depends(get_db)):
    """Get comprehensive dashboard statistics"""
    now = datetime.now(timezone.utc)
    yesterday = now - timedelta(hours=24)

    # Get all counts
    total_users = await get_count(db, "users")
    total_posts = await get_count(db, "posts", "deleted = false")
    total_comments = await get_count(db, "comments", "is_deleted = false")
    total_reports = await get_count(db, "reports")
    total_likes = await get_count(db, "likes")

    # 24h metrics
    active_users_24h = await get_count(db, "users", f"last_active >= '{yesterday.isoformat()}'")
    new_users_24h = await get_count(db, "users", f"created_at >= '{yesterday.isoformat()}'")
    new_posts_24h = await get_count(db, "posts", f"created_at >= '{yesterday.isoformat()}' AND deleted = false")

    return DashboardStats(
        total_users=total_users,
        total_posts=total_posts,
        total_comments=total_comments,
        total_reports=total_reports,
        active_users_24h=active_users_24h,
        new_users_24h=new_users_24h,
        new_posts_24h=new_posts_24h,
        total_likes=total_likes
    )

@app.get("/users", response_model=UserManagementResponse)
async def get_all_users(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None),
    filter_suspended: Optional[bool] = Query(None),
    sort: str = Query("newest", regex="^(newest|oldest|username)$"),
    db: AsyncSession = Depends(get_db)
):
    """Get users with filtering and pagination"""
    from sqlalchemy import text

    conditions = []
    if search:
        conditions.append(f"(username LIKE '%{search}%' OR email LIKE '%{search}%')")
    if filter_suspended is not None:
        conditions.append(f"is_suspended = {filter_suspended}")

    where_clause = " AND ".join(conditions) if conditions else "1=1"
    order_clause = {"newest": "created_at DESC", "oldest": "created_at ASC", "username": "username ASC"}[sort]

    offset = (page - 1) * limit

    query = text(f"""
        SELECT id, username, email, bio, is_verified, is_private, is_suspended, suspend_reason,
               followers_count, following_count, created_at, last_active
        FROM users
        WHERE {where_clause}
        ORDER BY {order_clause}
        LIMIT :limit OFFSET :offset
    """)
    result = await db.execute(query, {"limit": limit, "offset": offset})

    users = []
    for row in result.fetchall():
        users.append({
            "id": row[0],
            "username": row[1],
            "email": row[2],
            "bio": row[3],
            "is_verified": row[4],
            "is_private": row[5],
            "is_suspended": row[6],
            "suspend_reason": row[7],
            "followers_count": row[8],
            "following_count": row[9],
            "created_at": row[10].isoformat() if row[10] else None,
            "last_active": row[11].isoformat() if row[11] else None
        })

    total = await get_count(db, "users", where_clause)

    return UserManagementResponse(users=users, total=total, page=page, limit=limit)

@app.get("/users/{user_id}")
async def get_user_detail(user_id: int, db: AsyncSession = Depends(get_db)):
    """Get detailed user information"""
    from sqlalchemy import text
    result = await db.execute(text("""
        SELECT id, username, email, bio, profile_pic, is_verified, is_private, is_suspended,
               suspend_reason, followers_count, following_count, created_at, last_active
        FROM users WHERE id = :user_id
    """), {"user_id": user_id})
    row = result.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="User not found")

    return {
        "id": row[0],
        "username": row[1],
        "email": row[2],
        "bio": row[3],
        "profile_pic": row[4],
        "is_verified": row[5],
        "is_private": row[6],
        "is_suspended": row[7],
        "suspend_reason": row[8],
        "followers_count": row[9],
        "following_count": row[10],
        "created_at": row[11].isoformat() if row[11] else None,
        "last_active": row[12].isoformat() if row[12] else None
    }

@app.post("/users/{user_id}/suspend")
async def suspend_user(
    user_id: int,
    reason: str = Query(..., min_length=1, max_length=200),
    admin_id: int = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """Suspend a user"""
    from sqlalchemy import text
    await db.execute(
        text("UPDATE users SET is_suspended = true, suspend_reason = :reason WHERE id = :user_id"),
        {"reason": reason, "user_id": user_id}
    )
    await log_admin_action(db, admin_id, "suspend", "user", user_id, reason)
    await db.flush()
    return {"status": "suspended", "user_id": user_id, "reason": reason}

@app.post("/users/{user_id}/unsuspend")
async def unsuspend_user(
    user_id: int,
    admin_id: int = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """Unsuspend a user"""
    from sqlalchemy import text
    await db.execute(
        text("UPDATE users SET is_suspended = false, suspend_reason = '' WHERE id = :user_id"),
        {"user_id": user_id}
    )
    await log_admin_action(db, admin_id, "unsuspend", "user", user_id)
    await db.flush()
    return {"status": "unsuspended", "user_id": user_id}

@app.post("/users/{user_id}/verify")
async def verify_user(
    user_id: int,
    admin_id: int = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """Verify a user"""
    from sqlalchemy import text
    await db.execute(
        text("UPDATE users SET is_verified = true WHERE id = :user_id"),
        {"user_id": user_id}
    )
    await log_admin_action(db, admin_id, "verify", "user", user_id)
    await db.flush()
    return {"status": "verified", "user_id": user_id}

@app.delete("/users/{user_id}")
async def delete_user(
    user_id: int,
    admin_id: int = Query(...),
    reason: str = Query(..., min_length=1),
    db: AsyncSession = Depends(get_db)
):
    """Delete a user and all associated data"""
    from sqlalchemy import text

    # Delete all user data
    tables = ["posts", "comments", "likes", "followers", "messages", "notifications", "saved_posts", "reports"]
    for table in tables:
        await db.execute(text(f"DELETE FROM {table} WHERE user_id = :user_id"), {"user_id": user_id})

    await db.execute(text("DELETE FROM users WHERE id = :user_id"), {"user_id": user_id})
    await log_admin_action(db, admin_id, "delete", "user", user_id, reason)
    await db.flush()
    return {"status": "deleted", "user_id": user_id}

@app.get("/posts", response_model=PostManagementResponse)
async def get_all_posts(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None),
    filter_reported: bool = Query(False),
    sort: str = Query("newest", regex="^(newest|oldest|popular)$"),
    db: AsyncSession = Depends(get_db)
):
    """Get posts with filtering"""
    from sqlalchemy import text

    conditions = ["p.deleted = false"]
    if search:
        conditions.append(f"p.caption LIKE '%{search}%'")
    if filter_reported:
        conditions.append("r.id IS NOT NULL")

    where_clause = " AND ".join(conditions)
    order_clause = {"newest": "p.created_at DESC", "oldest": "p.created_at ASC", "popular": "p.likes_count DESC"}[sort]

    join_clause = "LEFT JOIN reports r ON p.id = r.post_id" if filter_reported else ""

    offset = (page - 1) * limit

    query = text(f"""
        SELECT DISTINCT p.id, p.user_id, p.caption, p.is_story, p.is_reel, p.is_audio,
               p.likes_count, p.comments_count, p.view_count, p.created_at
        FROM posts p {join_clause}
        WHERE {where_clause}
        ORDER BY {order_clause}
        LIMIT :limit OFFSET :offset
    """)
    result = await db.execute(query, {"limit": limit, "offset": offset})

    posts = []
    for row in result.fetchall():
        posts.append({
            "id": row[0],
            "user_id": row[1],
            "caption": row[2],
            "is_story": row[3],
            "is_reel": row[4],
            "is_audio": row[5],
            "likes_count": row[6],
            "comments_count": row[7],
            "view_count": row[8],
            "created_at": row[9].isoformat() if row[9] else None
        })

    total = await get_count(db, "posts", "deleted = false")

    return PostManagementResponse(posts=posts, total=total, page=page, limit=limit)

@app.delete("/posts/{post_id}")
async def delete_post_admin(
    post_id: int,
    admin_id: int = Query(...),
    reason: str = Query(..., min_length=1),
    db: AsyncSession = Depends(get_db)
):
    """Admin delete a post"""
    from sqlalchemy import text
    await db.execute(
        text("UPDATE posts SET deleted = true WHERE id = :post_id"),
        {"post_id": post_id}
    )
    await log_admin_action(db, admin_id, "delete", "post", post_id, reason)
    await db.flush()
    return {"status": "deleted", "post_id": post_id}

@app.get("/reports", response_model=ReportManagementResponse)
async def get_reports(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None, regex="^(pending|resolved|dismissed)$"),
    db: AsyncSession = Depends(get_db)
):
    """Get reports with filtering"""
    from sqlalchemy import text

    conditions = []
    if status:
        conditions.append(f"status = '{status}'")

    where_clause = " AND ".join(conditions) if conditions else "1=1"
    offset = (page - 1) * limit

    query = text(f"""
        SELECT id, reporter_id, post_id, reason, status, created_at
        FROM reports
        WHERE {where_clause}
        ORDER BY created_at DESC
        LIMIT :limit OFFSET :offset
    """)
    result = await db.execute(query, {"limit": limit, "offset": offset})

    reports = []
    for row in result.fetchall():
        reports.append({
            "id": row[0],
            "reporter_id": row[1],
            "post_id": row[2],
            "reason": row[3],
            "status": row[4],
            "created_at": row[5].isoformat() if row[5] else None
        })

    total = await get_count(db, "reports", where_clause)

    return ReportManagementResponse(reports=reports, total=total, page=page, limit=limit)

@app.post("/reports/{report_id}/resolve")
async def resolve_report(
    report_id: int,
    admin_id: int = Query(...),
    action: str = Query(..., regex="^(resolved|dismissed)$"),
    db: AsyncSession = Depends(get_db)
):
    """Resolve or dismiss a report"""
    from sqlalchemy import text
    await db.execute(
        text("UPDATE reports SET status = :status WHERE id = :report_id"),
        {"status": action, "report_id": report_id}
    )
    await log_admin_action(db, admin_id, f"resolve_{action}", "report", report_id)
    await db.flush()
    return {"status": action, "report_id": report_id}

@app.get("/audit-log", response_model=List[AdminActionResponse])
async def get_audit_log(
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
    admin_id: Optional[int] = Query(None),
    action_type: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """Get admin audit log"""
    from sqlalchemy import text

    conditions = []
    if admin_id:
        conditions.append(f"admin_id = {admin_id}")
    if action_type:
        conditions.append(f"action_type = '{action_type}'")

    where_clause = " AND ".join(conditions) if conditions else "1=1"
    offset = (page - 1) * limit

    query = text(f"""
        SELECT id, admin_id, action_type, target_type, target_id, reason, created_at
        FROM admin_actions
        WHERE {where_clause}
        ORDER BY created_at DESC
        LIMIT :limit OFFSET :offset
    """)
    result = await db.execute(query, {"limit": limit, "offset": offset})

    return [
        AdminActionResponse(
            id=row[0],
            admin_id=row[1],
            action_type=row[2],
            target_type=row[3],
            target_id=row[4],
            reason=row[5],
            created_at=row[6].isoformat() if row[6] else ""
        )
        for row in result.fetchall()
    ]

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "admin-service"}
