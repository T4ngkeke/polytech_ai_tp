"""
document_service.py — the teacher's document lists, ownership and deletion.

Uploads go through structured_upload.py (PDF → MinerU → index); this module
lists what a lab or class uses and deletes a document with what came from it.
"""

import uuid
from datetime import datetime

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from backend.app.models import (
    Class, DocChunk, Document, DocumentRevision, IngestionJob, JobStatus, Lab, User,
    _utcnow,
)
from backend.app.services.document_cleanup import aware

# The jobs that read a file (worker/queue.py claims them in this order).
READING_TASK_KINDS = ("odp_parse", "pdf_parse")
# The time left is guessed only after this many pages.
PAGES_BEFORE_ESTIMATE = 3


def reading_progress(progress: dict | None, now: datetime) -> dict | None:
    """Pages read of a PDF job (worker/structured_ingest.py writes them), with
    the seconds left at the pace of the pages read so far."""
    if not progress or not progress.get("total"):
        return None
    done, total = progress["done"], progress["total"]
    seconds_left = None
    if PAGES_BEFORE_ESTIMATE <= done < total:
        elapsed = (now - aware(datetime.fromisoformat(progress["started_at"]))).total_seconds()
        seconds_left = max(0, round(elapsed / done * (total - done)))
    return {"done": done, "total": total, "seconds_left": seconds_left}


async def _jobs_ahead(db: AsyncSession, job: IngestionJob) -> int:
    """Reading jobs the worker takes before this queued one."""
    return await db.scalar(select(func.count()).select_from(IngestionJob).where(
        IngestionJob.task_kind.in_(READING_TASK_KINDS), IngestionJob.id != job.id,
        IngestionJob.status.in_((JobStatus.queued, JobStatus.processing)),
        or_(IngestionJob.priority < job.priority,
            and_(IngestionJob.priority == job.priority, IngestionJob.created_at < job.created_at)))) or 0

async def list_lab_documents(db: AsyncSession, lab_id: uuid.UUID,
                             class_id: uuid.UUID | None = None) -> list[dict]:
    """Documents a lab uses, with status + processing summary (pages/chunks).

    With class_id, the class-wide documents (lab_id NULL) come first: the
    research tools of every lab of the class read them too. Each summary
    names its scope, "class" or "lab".
    """
    where = Document.lab_id == lab_id
    if class_id is not None:
        where = where | ((Document.class_id == class_id) & Document.lab_id.is_(None))
    return await _summaries(db, where)


async def list_class_documents(db: AsyncSession, class_id: uuid.UUID) -> list[dict]:
    """The class-wide documents of a class (lab_id NULL), with their summaries."""
    return await _summaries(db, (Document.class_id == class_id) & Document.lab_id.is_(None))


async def _latest_revisions(
    db: AsyncSession, document_ids: list[uuid.UUID]
) -> dict[uuid.UUID, DocumentRevision]:
    """Fetch the newest DocumentRevision for each document ID in a single query."""
    if not document_ids:
        return {}
    ranked = select(
        DocumentRevision,
        func.row_number().over(
            partition_by=DocumentRevision.document_id,
            order_by=(DocumentRevision.created_at.desc(), DocumentRevision.id.desc()),
        ).label("n"),
    ).where(DocumentRevision.document_id.in_(document_ids)).subquery()
    newest = aliased(DocumentRevision, ranked)
    revs = (await db.execute(select(newest).where(ranked.c.n == 1))).scalars()
    return {rev.document_id: rev for rev in revs}


async def _chunk_counts(
    db: AsyncSession, docs: list[Document]
) -> dict[tuple[uuid.UUID, uuid.UUID], int]:
    """Count indexed chunks for each document's active revision in a single query."""
    active_rev_ids = [doc.current_revision_id for doc in docs if doc.current_revision_id]
    if not active_rev_ids:
        return {}
    rows = (await db.execute(
        select(DocChunk.document_id, DocChunk.revision_id, func.count())
        .where(DocChunk.revision_id.in_(active_rev_ids))
        .group_by(DocChunk.document_id, DocChunk.revision_id)
    )).all()
    return {(doc_id, rev_id): count for doc_id, rev_id, count in rows}


async def _summaries(db: AsyncSession, where) -> list[dict]:
    docs = (await db.execute(
        select(Document).where(where, Document.lifecycle != "deleted")
        .order_by(Document.lab_id.is_not(None), Document.id)
    )).scalars().all()
    if not docs:
        return []

    chunk_counts = await _chunk_counts(db, docs)
    latest_by_doc = await _latest_revisions(db, [doc.id for doc in docs])

    summaries: list[dict] = []
    for doc in docs:
        chunk_count = (
            chunk_counts.get((doc.id, doc.current_revision_id), 0)
            if doc.current_revision_id else 0
        )
        latest = None
        rev = latest_by_doc.get(doc.id)
        if rev is not None:
            latest = {
                "id": str(rev.id),
                "processing_state": rev.processing_state,
                "publication_state": rev.publication_state,
                "parse_quality": (rev.report or {}).get("parse_quality"),
                "error_code": (rev.report or {}).get("error_code"),
            }
            if rev.processing_state in ("queued", "processing"):
                latest.update(await _reading_state(db, rev))
        summaries.append({
            "doc": doc,
            "chunk_count": chunk_count,
            "latest_revision": latest,
            "scope": "class" if doc.lab_id is None else "lab",
        })
    return summaries


async def list_all_documents(db: AsyncSession) -> list[dict]:
    """Every document in a class or lab that still exists, for the admin
    Documents tab: where it is, who uploaded it, and how its upload went.

    Two queries, whatever the number of documents: the documents with their
    class, lab and uploader, then the newest revision of each.
    """
    rows = (await db.execute(
        select(Document, Class.name, Lab.name, User.username)
        .join(Class, Class.id == Document.class_id)
        .outerjoin(Lab, Lab.id == Document.lab_id)
        .outerjoin(User, User.id == Document.uploaded_by)
        .where(Document.lifecycle != "deleted", Class.is_deleted.is_(False),
               or_(Document.lab_id.is_(None), Lab.is_deleted.is_(False)))
    )).all()
    latest = await _latest_revisions(db, [doc.id for doc, *_ in rows])

    out = []
    for doc, class_name, lab_name, uploader in rows:
        rev = latest.get(doc.id)
        out.append({
            "id": doc.id, "filename": doc.filename, "status": doc.status.value,
            "structured": doc.structured, "current_revision_id": doc.current_revision_id,
            "page_count": doc.page_count, "error_message": doc.error_message,
            "class_id": doc.class_id, "class_name": class_name,
            "lab_id": doc.lab_id, "lab_name": lab_name, "uploaded_by": uploader,
            "uploaded_at": rev.created_at if rev else None,
            "latest_revision": {
                "processing_state": rev.processing_state,
                "publication_state": rev.publication_state,
                "error_code": (rev.report or {}).get("error_code"),
            } if rev else None,
        })
    # Newest upload first; documents without a revision (older uploads) last.
    out.sort(key=lambda d: (d["uploaded_at"] is not None, aware(d["uploaded_at"])), reverse=True)
    return out


async def _reading_state(db: AsyncSession, rev: DocumentRevision) -> dict:
    """Where a revision waiting to be read stands: jobs ahead, or pages read."""
    job = await db.scalar(select(IngestionJob).where(IngestionJob.revision_id == rev.id))
    if job is None or job.task_kind not in READING_TASK_KINDS:
        return {}
    if job.status == JobStatus.queued:
        return {"jobs_ahead": await _jobs_ahead(db, job)}
    if job.status == JobStatus.processing:
        return {"progress": reading_progress((job.payload or {}).get("progress"), _utcnow())}
    return {}


async def get_owned_document(
    db: AsyncSession, document_id: uuid.UUID, teacher_id: uuid.UUID
) -> Document | None:
    """Return the document only if it belongs to a class the teacher owns."""
    stmt = (
        select(Document)
        .join(Class, Class.id == Document.class_id)
        .where(Document.id == document_id, Class.teacher_id == teacher_id, Document.lifecycle != "deleted")
    )
    return (await db.execute(stmt)).scalar_one_or_none()

