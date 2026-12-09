"""routers/admin_users.py — Admin user management, quotas, passwords, and CSV import."""

import csv
import io
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.auth import hash_password_async, require_admin
from backend.app.config import settings
from backend.app.database import get_db
from backend.app.models import User
from backend.app.schemas import (
    CSVImportPreviewResponse,
    UpdateQuotaRequest,
    UpdateRoleRequest,
    UserCreateRequest,
    UserResponse,
)
from backend.app.services import quota_service

router = APIRouter()


async def _get_active_user_or_404(
    db: AsyncSession, user_id: uuid.UUID, detail: str = "User not found",
) -> User:
    """Fetch a non-deleted user by id or raise 404."""
    user = (await db.execute(
        select(User).where(User.id == user_id, User.is_deleted.is_(False))
    )).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)
    return user


@router.get("/users", response_model=list[UserResponse])
async def list_users(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> list[UserResponse]:
    """Return all non-deleted users."""
    users = (await db.execute(select(User).where(User.is_deleted.is_(False)))).scalars().all()
    return [UserResponse.model_validate(u) for u in users]


@router.post("/users", response_model=UserResponse, status_code=201)
async def create_user(
    body: UserCreateRequest,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> UserResponse:
    """Create a new platform user. Returns 409 if username already exists."""
    existing = (await db.execute(select(User).where(User.username == body.username))).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Username '{body.username}' is already taken",
        )
    user = User(
        username=body.username,
        hashed_password=await hash_password_async(body.password),
        role=body.role,
        daily_token_quota=body.daily_token_quota,
        weekly_token_quota=body.weekly_token_quota,
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return UserResponse.model_validate(user)


@router.put("/users/{user_id}/quota", response_model=UserResponse)
async def update_quota(
    user_id: uuid.UUID,
    body: UpdateQuotaRequest,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> UserResponse:
    """Update the daily (and, when given, weekly) token quota of a user."""
    user = await _get_active_user_or_404(db, user_id)
    user.daily_token_quota = body.daily_token_quota
    if body.weekly_token_quota is not None:
        user.weekly_token_quota = body.weekly_token_quota
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return UserResponse.model_validate(user)


@router.post("/users/{user_id}/quota-refill")
async def refill_quota(
    user_id: uuid.UUID,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> dict:
    """Give any user a full day and week again; usage is kept (quota_service)."""
    user = await _get_active_user_or_404(db, user_id)
    usage = await quota_service.refill(db, student=user, by=admin.id)
    await db.commit()
    return {
        "used": usage.used, "limit": usage.limit,
        "week_used": usage.week_used, "week_limit": usage.week_limit,
    }


@router.put("/users/{user_id}/role", response_model=UserResponse)
async def update_role(
    user_id: uuid.UUID,
    body: UpdateRoleRequest,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> UserResponse:
    """Change a user's role. An admin cannot change their own role (400)."""
    user = await _get_active_user_or_404(db, user_id)
    if body.role != user.role and user.id == _admin.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="cannot_change_own_role")
    user.role = body.role
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return UserResponse.model_validate(user)


@router.put("/users/{user_id}/password", response_model=UserResponse)
async def reset_user_password(
    user_id: uuid.UUID,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> UserResponse:
    """Reset a user's password to settings.RESET_PASSWORD and force change at next login."""
    user = await _get_active_user_or_404(db, user_id)
    user.hashed_password = await hash_password_async(settings.RESET_PASSWORD)
    user.must_change_password = True
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return UserResponse.model_validate(user)


@router.delete("/users/{user_id}", status_code=204)
async def delete_user(
    user_id: uuid.UUID,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> Response:
    """Soft-delete a user. An admin cannot delete their own account (400)."""
    user = await _get_active_user_or_404(db, user_id, detail="User not found or already deleted")
    if user.id == _admin.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="cannot_delete_self")
    user.is_deleted = True
    db.add(user)
    await db.flush()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/users/import", response_model=CSVImportPreviewResponse)
async def import_users_csv(
    file: UploadFile = File(...),
    force: bool = Query(False, description="If true, execute the import. Otherwise dry-run."),
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> CSVImportPreviewResponse:
    """CSV bulk import: username, password, role (optional). Dry-run by default.

    An existing username gets the new password (its role stays); a deleted
    account with that name is restored.
    """
    text = (await file.read()).decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="CSV file is empty or has no data rows")

    required_cols = {"username", "password"}
    if rows[0].keys() and not required_cols.issubset(set(rows[0].keys())):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"CSV must contain columns: {', '.join(required_cols)}. Found: {', '.join(rows[0].keys())}",
        )

    existing_usernames = {row[0] for row in (await db.execute(select(User.username))).all()}
    to_create, to_update, conflicts = [], [], []
    seen_in_file: set[str] = set()

    for i, row in enumerate(rows, start=2):
        username = (row.get("username") or "").strip()
        password = (row.get("password") or "").strip()
        role_str = (row.get("role") or "student").strip().lower()

        if not username or not password:
            conflicts.append({"row": i, "username": username, "reason": "Missing username or password"})
            continue
        if username in seen_in_file:
            conflicts.append({"row": i, "username": username, "reason": "Duplicate username in file"})
            continue
        seen_in_file.add(username)
        if role_str not in ("student", "teacher", "admin"):
            role_str = "student"

        entry = {"username": username, "password": password, "role": role_str}
        (to_update if username in existing_usernames else to_create).append(entry)

    response = CSVImportPreviewResponse(
        total=len(rows), to_create=len(to_create), to_update=len(to_update),
        conflicts=conflicts, forced=force,
    )
    if force:
        for entry in to_create:
            db.add(User(
                username=entry["username"],
                hashed_password=await hash_password_async(entry["password"]),
                role=entry["role"],
            ))
        response.created = len(to_create)

        for entry in to_update:
            user = (await db.execute(select(User).where(User.username == entry["username"]))).scalar_one()
            user.hashed_password = await hash_password_async(entry["password"])
            user.is_deleted = False
            db.add(user)
        response.updated = len(to_update)
        await db.flush()

    return response
