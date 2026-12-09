"""routers/student.py — Student classes, lab documents, quota usage, and memories.

Conversation session CRUD, search, and export live in ``student_sessions.py``
and are mounted on ``router``.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.agent.tools.access import readable_files
from backend.app.auth import get_current_user, require_student
from backend.app.database import get_db
from backend.app.models import Class, ClassStudent, Document, Lab, User
from backend.app.routers import student_sessions
from backend.app.schemas import ClassResponse, JoinClassRequest, JoinClassResponse, LabResponse
from backend.app.services import feature_service, memory_service, notification_service, quota_service

router = APIRouter(prefix="/api/student", tags=["student"])
router.include_router(student_sessions.router)


# ===================================================================
# Classes & labs
# ===================================================================


@router.post("/classes/join", response_model=JoinClassResponse, status_code=201)
async def join_class(
    body: JoinClassRequest,
    current_user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> JoinClassResponse:
    """Join a class using a 6-character invite code (404 invalid, 409 already joined)."""
    target_class = (await db.execute(
        select(Class).where(Class.invite_code == body.invite_code.upper())
    )).scalar_one_or_none()
    if target_class is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid invite code")

    existing = await db.scalar(select(ClassStudent.class_id).where(
        ClassStudent.class_id == target_class.id, ClassStudent.student_id == current_user.id))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already joined this class",
        )

    membership = ClassStudent(class_id=target_class.id, student_id=current_user.id)
    db.add(membership)
    await db.flush()
    await db.refresh(membership)
    return JoinClassResponse(
        class_id=target_class.id,
        class_name=target_class.name,
        joined_at=membership.joined_at,
    )


@router.get("/classes", response_model=list[ClassResponse])
async def list_joined_classes(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> list[ClassResponse]:
    """List all classes the student has joined."""
    classes = (await db.execute(
        select(Class)
        .join(ClassStudent, ClassStudent.class_id == Class.id)
        .where(ClassStudent.student_id == current_user.id, Class.is_deleted.is_(False))
        .order_by(Class.created_at.desc())
    )).scalars().all()
    return [ClassResponse.model_validate(c) for c in classes]


@router.get("/classes/{class_id}/labs", response_model=list[LabResponse])
async def list_labs_for_class(
    class_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> list[LabResponse]:
    """List labs for a class the student has joined."""
    membership = await db.scalar(select(ClassStudent.class_id).where(
        ClassStudent.class_id == class_id, ClassStudent.student_id == current_user.id))
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a member of this class",
        )

    labs = (await db.execute(
        select(Lab).where(Lab.class_id == class_id).order_by(Lab.created_at.desc())
    )).scalars().all()
    out = await feature_service.fill_effective(db, [LabResponse.model_validate(l) for l in labs])
    if await db.scalar(select(Class.exam_mode).where(Class.id == class_id)):
        for lab in out:
            lab.exam_files = len((await db.execute(
                readable_files(class_id, lab.id, exam_only=True))).all())
    return out


@router.delete("/classes/{class_id}/leave", status_code=204)
async def leave_class(
    class_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> Response:
    """Student voluntarily leaves a class."""
    membership = (await db.execute(select(ClassStudent).where(
        ClassStudent.class_id == class_id, ClassStudent.student_id == current_user.id
    ))).scalar_one_or_none()
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="You are not a member of this class",
        )
    await db.delete(membership)
    await db.flush()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/labs/{lab_id}/documents")
async def lab_documents(
    lab_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> list[dict]:
    """Course files available to a lab for the chat attachment menu (respects exam mode)."""
    lab = await db.get(Lab, lab_id)
    if lab is None or lab.is_deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lab not found")
    cls = await db.get(Class, lab.class_id)
    member = cls is not None and (cls.teacher_id == current_user.id or await db.scalar(
        select(ClassStudent.student_id).where(
            ClassStudent.class_id == lab.class_id, ClassStudent.student_id == current_user.id)))
    if not member:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You are not a member of the class that owns this lab")

    readable = readable_files(lab.class_id, lab_id, exam_only=bool(cls.exam_mode)).subquery()
    rows = (await db.execute(
        select(Document.id, Document.filename, Document.lab_id)
        .where(Document.id.in_(select(readable.c[0])))
        .order_by(Document.lab_id.is_(None), Document.filename)
    )).all()
    return [{'id': str(i), 'filename': name, 'scope': 'lab' if lab_ref else 'class'} for i, name, lab_ref in rows]


# ===================================================================
# Quota usage & reset requests
# ===================================================================


async def _usage_payload(db: AsyncSession, user: User) -> dict:
    usage = await quota_service.usage(db, user)
    state, state_at = await quota_service.reset_state(db, user.id)
    return {
        "used": usage.used, "limit": usage.limit,
        "week_used": usage.week_used, "week_limit": usage.week_limit,
        "blocked": usage.blocked,
        "resets_at": usage.resets_at.isoformat(),
        "week_resets_at": usage.week_resets_at.isoformat(),
        "reset_requested": state == "asked",
        "reset_state": state,
        "reset_state_at": state_at.isoformat() if state_at else None,
    }


@router.get("/usage")
async def get_usage(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Current user's day and week limits, usage, block state, and reset timestamps."""
    return await _usage_payload(db, current_user)


@router.post("/usage/reset-request")
async def request_quota_reset(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Ask teachers of joined classes for a quota reset when at the limit (409 if not blocked)."""
    usage = await quota_service.usage(db, current_user)
    if usage.blocked is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="not_at_limit")
    sent = await quota_service.request_reset(db, current_user)
    if sent:
        notification_service.notify(
            db, await notification_service.student_teachers(db, current_user.id), 'quota_request',
            student_id=current_user.id, student_name=current_user.username)
    await db.commit()
    return {**await _usage_payload(db, current_user), "sent": sent}


# ===================================================================
# Student memories
# ===================================================================


@router.get("/memories")
async def list_memories(
    class_id: uuid.UUID | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> dict:
    """List what the assistant remembers about the user per class, newest first."""
    return {
        "enabled": current_user.memory_enabled,
        "items": await memory_service.listing(db, current_user.id, class_id),
    }


@router.delete("/memories/{memory_id}", status_code=204)
async def delete_memory(
    memory_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> Response:
    """Permanently delete one own memory."""
    if not await memory_service.remove(db, current_user.id, memory_id=memory_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "memory_not_found")
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/memories")
async def delete_memories(
    class_id: uuid.UUID | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> dict:
    """Permanently delete all own memories (or those of one class)."""
    count = await memory_service.remove(db, current_user.id, class_id=class_id)
    await db.commit()
    return {"deleted": count}
