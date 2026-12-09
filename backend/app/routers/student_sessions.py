"""routers/student_sessions.py — Student conversation sessions, search, and export.

Audit rule: a student "delete" is a SOFT delete (is_deleted=True). The session is
hidden from the student, but permanently retained and visible to teacher/admin audit.
"""

from datetime import datetime, timezone
from typing import Literal
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.app.auth import get_current_user
from backend.app.database import get_db
from backend.app.models import ClassStudent, Lab, User
from backend.app.schemas import (
    SessionCreateRequest,
    SessionResponse,
    SessionUpdateRequest,
    SessionWithMessagesResponse,
)
from backend.app.services import export_service, search_service, session_service
from backend.app.services.research_runs import ResearchRuns

router = APIRouter()


@router.post("/labs/{lab_id}/sessions", response_model=SessionResponse, status_code=201)
async def create_session_in_lab(
    lab_id: uuid.UUID,
    body: SessionCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> SessionResponse:
    """Create a new chat session within a lab after checking class membership."""
    lab = (await db.execute(select(Lab).where(Lab.id == lab_id))).scalar_one_or_none()
    if lab is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lab not found")

    membership = await db.scalar(select(ClassStudent.class_id).where(
        ClassStudent.class_id == lab.class_id, ClassStudent.student_id == current_user.id))
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a member of the class that owns this lab",
        )

    session = await session_service.create_session(
        db, user_id=current_user.id, lab_id=lab_id, title=body.title
    )
    # Commit before returning 201 so an immediate follow-up /stream request sees the row.
    await db.commit()
    return SessionResponse.model_validate(session)


@router.get("/sessions", response_model=list[SessionResponse])
async def list_sessions(
    lab_id: uuid.UUID | None = Query(None, description="Filter by lab ID"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> list[SessionResponse]:
    """Return all non-deleted sessions belonging to the authenticated user."""
    sessions = await session_service.list_sessions_for_student(
        db, user_id=current_user.id, lab_id=lab_id
    )
    return [SessionResponse.model_validate(s) for s in sessions]


@router.get("/sessions/{session_id}", response_model=SessionWithMessagesResponse)
async def get_session(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> SessionWithMessagesResponse:
    """Return message history and live-checked citations for an owned session."""
    session = await session_service.get_session_with_messages(db, session_id)
    if session.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this session",
        )
    if session.is_deleted or await session_service.hidden_in_exam(db, session_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    response = SessionWithMessagesResponse.model_validate(session)
    factory = async_sessionmaker(db.bind, expire_on_commit=False)
    citations = await ResearchRuns(factory).load_session_citations(
        session_id=session_id, user_id=current_user.id)
    for message in response.messages:
        message.citations = citations.get(message.id, [])
    return response


@router.put("/sessions/{session_id}", response_model=SessionResponse)
async def update_session_title(
    session_id: uuid.UUID,
    body: SessionUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> SessionResponse:
    """Rename a session of the authenticated user, pin or unpin it, or both."""
    session = await session_service.get_session_by_id(db, session_id)
    if session.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this session",
        )
    if session.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    if body.title is None and body.pinned is None:
        raise HTTPException(status_code=422, detail="nothing_to_change")

    if body.title is not None:
        session = await session_service.rename_session(db, session, body.title)
    if body.pinned is not None:
        session.pinned = body.pinned
        await db.flush()
    return SessionResponse.model_validate(session)


@router.delete("/sessions/{session_id}", status_code=204)
async def soft_delete_own_session(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> Response:
    """Soft-delete (hide) the student's own session; retained for teacher/admin audit."""
    session = await session_service.get_session_by_id(db, session_id)
    if session.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this session",
        )
    await session_service.soft_delete_session(db, session)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/search")
async def search_conversations(
    q: str = Query(..., min_length=2, max_length=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> list[dict]:
    """Search own conversations (titles and messages), newest match first."""
    return await search_service.student_search(db, current_user.id, q.strip())


@router.get("/export")
async def export_conversations(
    format: Literal["json", "md"] = Query("json"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> Response:
    """Download all visible conversations as JSON or Markdown (excludes deleted/test sessions)."""
    now = datetime.now(timezone.utc)
    convs = await export_service.conversations(db, current_user.id)
    if format == "md":
        body, media = export_service.as_markdown(current_user.username, convs, now), "text/markdown"
    else:
        body, media = export_service.as_json(current_user.username, convs, now), "application/json"
    filename = f"edu-llm-{now:%Y%m%d}.{format}"
    return Response(
        content=body, media_type=f"{media}; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
