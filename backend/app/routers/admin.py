"""routers/admin.py — Admin-only platform oversight, analytics, and maintenance.

User management and CSV import live in ``admin_users.py``; LLM routing and
server health checks live in ``admin_llm.py``. Both are mounted on ``router``.
"""

from datetime import datetime, timedelta, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.auth import require_admin
from backend.app.database import get_db
from backend.app.models import Message, Session, User, UserRole
from backend.app.routers import admin_llm, admin_users
from backend.app.schemas import (
    AdminAnalyticsResponse,
    AdminClassResponse,
    AdminDocumentResponse,
    ClassResponse,
    DailyUsage,
    LabResponse,
    PruneRequest,
    PruneResponse,
    TransferClassRequest,
)
from backend.app.services import (
    analytics_service,
    class_service,
    document_service,
    feature_service,
    lab_service,
)

router = APIRouter(prefix="/api/admin", tags=["admin"])
router.include_router(admin_users.router)
router.include_router(admin_llm.router)


@router.get("/classes", response_model=list[AdminClassResponse])
async def list_all_classes(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> list[AdminClassResponse]:
    """List all non-deleted classes system-wide with owner info and activity counts."""
    classes = await class_service.list_all_classes(db, skip=skip, limit=limit)
    owners = {
        u.id: u
        for u in (await db.scalars(
            select(User).where(User.id.in_({c.teacher_id for c in classes}))
        )).all()
    } if classes else {}
    counts = await analytics_service.get_class_overview(db, [c.id for c in classes])
    out = []
    for c in classes:
        owner = owners.get(c.teacher_id)
        out.append(AdminClassResponse.model_validate(c).model_copy(update={
            "teacher_username": owner.username if owner else None,
            "teacher_ok": (owner is not None and not owner.is_deleted
                           and owner.role in (UserRole.teacher, UserRole.admin)),
            **counts[c.id],
        }))
    return out


@router.put("/classes/{class_id}/transfer", response_model=ClassResponse)
async def transfer_class(
    class_id: uuid.UUID,
    body: TransferClassRequest,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> ClassResponse:
    """Force-change the teacher_id of any class."""
    cls = await class_service.get_class_by_id(db, class_id)
    cls = await class_service.transfer_class(db, cls, new_teacher_id=body.teacher_id)
    return ClassResponse.model_validate(cls)


@router.get("/documents", response_model=list[AdminDocumentResponse])
async def list_all_documents(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> list[AdminDocumentResponse]:
    """Every course document of every class, newest upload first."""
    return [AdminDocumentResponse(**row) for row in await document_service.list_all_documents(db)]


@router.get("/labs", response_model=list[LabResponse])
async def list_all_labs(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> list[LabResponse]:
    """List all non-deleted labs system-wide."""
    labs = await lab_service.list_all_labs(db, skip=skip, limit=limit)
    return await feature_service.fill_effective(db, [LabResponse.model_validate(l) for l in labs])


@router.get("/analytics", response_model=AdminAnalyticsResponse)
async def get_global_analytics(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> AdminAnalyticsResponse:
    """Global token usage dashboard with 30-day daily breakdown."""
    result = await analytics_service.get_global_analytics(db)
    return AdminAnalyticsResponse(
        total_tokens=result.total_tokens,
        total_requests=result.total_requests,
        active_users_7d=result.active_users_7d,
        daily_breakdown=[
            DailyUsage(date=d["date"], tokens=d["tokens"], requests=d["requests"])
            for d in result.daily_breakdown
        ],
    )


@router.delete("/sessions/{session_id}", status_code=204)
async def hard_delete_session(
    session_id: uuid.UUID,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> Response:
    """Hard-delete a session and all its messages to purge inappropriate content."""
    session = (await db.execute(select(Session).where(Session.id == session_id))).scalar_one_or_none()
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    await db.execute(delete(Message).where(Message.session_id == session_id))
    await db.delete(session)
    await db.flush()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/maintenance/prune", response_model=PruneResponse)
async def prune_old_data(
    body: PruneRequest,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> PruneResponse:
    """Hard-delete sessions and messages older than `older_than_days` (dry_run counts only)."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=body.older_than_days)
    old_session_ids = list((await db.scalars(select(Session.id).where(Session.created_at < cutoff))).all())

    messages_deleted = 0
    if old_session_ids:
        messages_deleted = await db.scalar(
            select(func.count(Message.id)).where(Message.session_id.in_(old_session_ids))
        ) or 0
        if not body.dry_run:
            await db.execute(delete(Message).where(Message.session_id.in_(old_session_ids)))
            await db.execute(delete(Session).where(Session.id.in_(old_session_ids)))
    await db.flush()
    return PruneResponse(
        dry_run=body.dry_run,
        sessions_deleted=len(old_session_ids),
        messages_deleted=messages_deleted,
    )
