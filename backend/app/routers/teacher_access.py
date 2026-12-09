"""Helpers shared by the teacher route modules: storage root and ownership/access checks."""

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.config import settings
from backend.app.models import Class, ClassStudent, Document, Lab, RuleItem, User, UserRole
from backend.app.services import class_service, document_service, lab_service


def get_storage_root() -> str:
    """Storage root for uploaded documents (overridable in tests)."""
    return settings.DOCUMENTS_STORAGE_ROOT


async def _verify_class_ownership(db: AsyncSession, class_id: uuid.UUID, teacher: User) -> Class:
    """Fetch a class (404 if missing) and assert the teacher owns it (403 otherwise)."""
    cls = await class_service.get_class_by_id(db, class_id)
    if cls.teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    return cls


# The routes an admin uses too, on any class (the admin Classes page): listing
# labs and students, analytics, locking, renaming and deleting. The other
# teacher routes (rules, documents, exam mode...) stay the owner's alone.
async def _class_access(db: AsyncSession, class_id: uuid.UUID, user: User) -> Class:
    """A class for its teacher or an admin (404 if missing, 403 otherwise)."""
    if user.role == UserRole.admin:
        return await class_service.get_class_by_id(db, class_id)
    return await _verify_class_ownership(db, class_id, user)


async def _lab_access(db: AsyncSession, lab_id: uuid.UUID, user: User) -> Lab:
    """A lab for the teacher of its class or an admin (404 if missing, 403 otherwise)."""
    lab = await lab_service.get_lab_by_id(db, lab_id)
    if user.role != UserRole.admin:
        await lab_service.verify_lab_ownership(db, lab, teacher_id=user.id)
    return lab


async def owned_document_or_404(
    db: AsyncSession, document_id: uuid.UUID, teacher: User,
) -> Document:
    """Fetch a non-deleted document owned by the teacher, or raise 404."""
    doc = await document_service.get_owned_document(db, document_id, teacher.id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return doc


async def verify_student_in_teacher_classes(
    db: AsyncSession, student_id: uuid.UUID, teacher: User,
) -> None:
    """Raise 404 unless the student is enrolled in at least one active class of the teacher."""
    found = await db.scalar(
        select(ClassStudent.student_id)
        .join(Class, Class.id == ClassStudent.class_id)
        .where(
            ClassStudent.student_id == student_id,
            Class.teacher_id == teacher.id,
            Class.is_deleted.is_(False),
        )
        .limit(1)
    )
    if found is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not in your classes")


async def owned_rule_item_or_404(
    db: AsyncSession, item_id: uuid.UUID, teacher: User,
) -> RuleItem:
    """Fetch a rule item belonging to one of the teacher's classes, or raise 404."""
    item = await db.scalar(
        select(RuleItem)
        .join(Class, Class.id == RuleItem.class_id)
        .where(RuleItem.id == item_id, Class.teacher_id == teacher.id)
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rule not found")
    return item
