"""
routers/chat.py — the streaming chat endpoint.

1. Gate checks: session ownership, class membership (or the owning teacher's
   test drive), an open lab, the tools allowed in the lab, the daily quota.
2. The teacher's rules (class, lab, student) become part of the system prompt.
3. The research agent answers (services/research_service.py). A class in exam
   mode searches only the files its teacher allowed in the exam; with none, the
   agent has no tools at all. The answer is saved with its citations and billed
   call by call before it is sent as server-sent events.

Models and limits come from SystemConfig (admin) with environment fallbacks.
"""

import asyncio
import json
import logging
import time
import uuid
from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import Any, Callable

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.app.agent.context.history import history_budget
from backend.app.agent.model import GREEDY, ResearchModel
from backend.app.agent.result import ResearchQuotaExceeded
from backend.app.agent.tools.access import create_scope
from backend.app.config import settings
from backend.app.auth import get_current_user
from backend.app.database import get_db
from backend.app.models import (
    ChatRefusal,
    CitationOpen,
    Class,
    ClassStudent,
    Lab,
    Message,
    MessageCitation,
    MessageFeedback,
    SenderType,
    Session,
    User,
    UserRole,
)
from backend.app.schemas import ChatStreamRequest, CitationOpenedRequest, CodeResultRequest, MessageFeedbackRequest
from backend.app.services import chat_file_service, feature_service, memory_service, quota_service, rule_service
from backend.app.services.session_service import visible_in_exam
from backend.app.agent.context import attachments as agent_attachments
from backend.app.agent.tools.files import FileTools
from backend.app.agent.context import memory as agent_memory
from backend.app.agent import follow_ups as agent_follow_ups
from backend.app.agent.context import compaction as agent_compaction
from backend.app.routers.teacher_access import get_storage_root
from backend.app.services.model_routing import Endpoint
from backend.app.services.model_servers import context_tokens
from backend.app.services.document_access import DocumentNotFound
from backend.app.services.research_runs import ResearchRuns, RunConflict
from backend.app.services.research_service import DEEP_NOTE, deep_limits, run_persisted_research
from backend.app.agent.tools.web import WebTools
from backend.app.agent.tools import code as agent_code
from backend.app.services.model_clients import (  # noqa: F401  (tests import _get_llm_config from here)
    get_llm_config as _get_llm_config, make_embed_fn as _make_embed_fn, make_rerank_fn as _make_rerank_fn,
)
from backend.app.services.research_vision import ResearchVision
from backend.app.services.session_titles import title_first_exchange

logger = logging.getLogger(__name__)
# Background memory reviews still running (a reference keeps each task alive).
_memory_reviews: set[asyncio.Task] = set()

# Seconds without an event before the research stream sends an SSE comment
# (proxies such as nginx close a stream after 60 s of silence by default).
KEEPALIVE_SECONDS = 15
# Messages read for the history; its size limit (agent/context/history.py) decides
# how many are sent.
HISTORY_MESSAGES = 1000


def language_model(agent: Endpoint):
    """The model that names the answer language before each answer
    (agent/context/language.py): the agent, without sampling. Tests replace it."""
    return ResearchModel(agent, sampling=GREEDY)


def _history_budget(context: int | None, limits) -> int:
    """Estimated tokens of history a question may carry."""
    return history_budget(context, limits.history_context_percent)


# Phase names emitted as `event: status` while a tool runs.
_STREAMED_PHASES = frozenset({
    'finding', 'reading', 'checking_image', 'checking_sources', 'searching_web', 'running_code',
})
# Queued tuple events forwarded directly as named SSE frames.
_DIRECT_EVENTS = frozenset({'code', 'code_output', 'step', 'question'})


def _sse(event: str | None, payload: Any, *, ensure_ascii: bool = True) -> str:
    """Format one server-sent event frame."""
    data = json.dumps(payload, ensure_ascii=ensure_ascii)
    return f"event: {event}\ndata: {data}\n\n" if event else f"data: {data}\n\n"


def _research_frames(items) -> list[str]:
    """Turn queued research items into SSE frames, coalescing consecutive draft chunks.

    Item shapes:
    - ``str``: a phase name -> ``event: status``
    - ``('draft', str)``: streamed draft text (coalesced) -> ``event: draft``
    - ``('draft', None)``: withdraw previous draft -> ``event: draft_reset``
    - ``('code' | 'code_output' | 'step' | 'question', dict)``: named SSE event
    """
    frames: list[str] = []
    draft_buf = ''

    def flush_draft() -> None:
        nonlocal draft_buf
        if draft_buf:
            frames.append(_sse('draft', draft_buf))
            draft_buf = ''

    for item in [*items, None]:
        if isinstance(item, tuple) and item[0] in _DIRECT_EVENTS:
            flush_draft()
            frames.append(_sse(item[0], item[1], ensure_ascii=False))
        elif isinstance(item, tuple) and item[1] is not None:
            draft_buf += item[1]
        else:
            flush_draft()
            if isinstance(item, tuple):
                frames.append("event: draft_reset\ndata: {}\n\n")
            elif item is not None:
                frames.append(_sse('status', {'phase': item}))
    return frames


router = APIRouter(prefix="/api/chat", tags=["chat"])

# The answer being written in each conversation, by this process (uvicorn runs
# one worker): another window of the same student asks whether one is running
# (GET /sessions/{id}/state) and may stop it (POST /sessions/{id}/stop).
_running: dict[uuid.UUID, asyncio.Task] = {}


async def _refuse(db: AsyncSession, user: User, lab_id, reason: str, code: int, detail: str):
    """Refuse a question before it starts, and count it for monitoring."""
    db.add(ChatRefusal(user_id=user.id, lab_id=lab_id, reason=reason))
    await db.commit()
    raise HTTPException(status_code=code, detail=detail)


# ===================================================================
# POST /api/chat/stream — request validation, context build, SSE loop
# ===================================================================


@dataclass
class _GateContext:
    """Validated session, lab permissions, attachments, and edit-version state."""
    session: Session
    lab_id: uuid.UUID
    class_id: uuid.UUID
    exam_mode: bool
    allowed: dict[str, bool]
    attachments: list[dict]
    version: tuple[uuid.UUID, list[uuid.UUID]] | None
    replaced: list[uuid.UUID]


@dataclass
class _ResearchContext:
    """Everything the SSE generator needs once DB gates and lookups succeed."""
    user_id: uuid.UUID
    lab_id: uuid.UUID
    class_id: uuid.UUID
    request_id: str
    scope: Any
    snapshot: dict[str, str]
    exam_mode: bool
    exam_no_files: bool
    deep: bool
    web: bool
    run_code: bool
    compact: bool
    memory_on: bool
    about: str
    allow_ask: bool
    attachments: list[dict]
    version: tuple[uuid.UUID, list[uuid.UUID]] | None
    loaded: Any
    earlier_citations: dict[str, dict]
    attachment_block: str
    images: list[str]
    long_files: list[dict]
    teaching_rules: str
    llm_config: dict[str, Any]
    agent: Endpoint
    vlm: Endpoint
    vision: ResearchVision | None
    context_limit: int | None
    limits: Any
    embedder: Callable
    embed_query: Callable
    research_factory: async_sessionmaker


async def _resolve_question_version(
    db: AsyncSession, session_id: uuid.UUID, version_of: uuid.UUID | None,
) -> tuple[tuple[uuid.UUID, list[uuid.UUID]] | None, list[uuid.UUID]]:
    """Validate an edit/retry of the latest question and list messages it supersedes."""
    if version_of is None:
        return None, []
    target = await db.get(Message, version_of)
    if (target is None or target.session_id != session_id
            or target.sender != SenderType.user or target.superseded_at is not None):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "message_not_found")
    later_question = await db.scalar(select(Message.id).where(
        Message.session_id == session_id, Message.sender == SenderType.user,
        Message.superseded_at.is_(None), Message.created_at > target.created_at).limit(1))
    if later_question is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "not_latest_question")
    replaced = list((await db.scalars(select(Message.id).where(
        Message.session_id == session_id, Message.superseded_at.is_(None),
        Message.created_at >= target.created_at))).all())
    return (target.version_of or target.id, replaced), replaced


async def _authorize_chat_request(
    db: AsyncSession, user: User, body: ChatStreamRequest,
) -> _GateContext:
    """Run all pre-flight gate checks before starting a research run."""
    session = (await db.execute(select(Session).where(
        Session.id == body.session_id, Session.user_id == user.id,
        Session.is_deleted.is_(False), visible_in_exam(),
    ))).scalar_one_or_none()
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found")
    if session.lab_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "session_without_lab")
    lab_id = session.lab_id

    lab = (await db.execute(select(Lab).where(
        Lab.id == lab_id, Lab.is_active.is_(True), Lab.is_deleted.is_(False),
    ))).scalar_one_or_none()
    if lab is None:
        await _refuse(db, user, lab_id, 'lab_locked', status.HTTP_403_FORBIDDEN,
                      "This lab is locked or no longer available")
    class_id = lab.class_id

    # The owning teacher's test-drive session bypasses student enrollment checks.
    is_owner_test_drive = False
    if session.is_test:
        owner_id = await db.scalar(select(Class.teacher_id).where(Class.id == class_id))
        is_owner_test_drive = owner_id == user.id
    if not is_owner_test_drive:
        membership = await db.scalar(select(ClassStudent.class_id).where(
            ClassStudent.class_id == class_id, ClassStudent.student_id == user.id))
        if membership is None:
            await _refuse(db, user, lab_id, 'not_member', status.HTTP_403_FORBIDDEN,
                          "You are not a member of the class that owns this lab")

    class_features, class_exam = (await db.execute(
        select(Class.features, Class.exam_mode).where(Class.id == class_id))).one()
    exam_mode = bool(class_exam)
    allowed = feature_service.effective(class_features, lab.feature_overrides, exam_mode=exam_mode)

    attachments: list[dict] = []
    if body.tools or body.attachments:
        if not all(allowed[tool] for tool in body.tools):
            await _refuse(db, user, lab_id, 'feature_off', status.HTTP_403_FORBIDDEN, 'feature_off')
        try:
            attachments = await chat_file_service.resolve_attachments(
                db, body.attachments, user_id=user.id, session_id=session.id,
                lab_id=lab_id, class_id=class_id, exam_mode=exam_mode, allowed=allowed)
        except chat_file_service.AttachmentError as exc:
            await _refuse(db, user, lab_id, exc.code, exc.status, exc.code)

    version, replaced = await _resolve_question_version(db, session.id, body.version_of)

    # Quota is checked once at start: a started question always finishes.
    blocked = (await quota_service.usage(db, user)).blocked
    if blocked:
        await _refuse(db, user, lab_id, f'{blocked}_quota', status.HTTP_429_TOO_MANY_REQUESTS,
                      f'{blocked}_quota_reached')
    if 'web' in body.tools and not settings.WEB_SEARCH_URL:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "web_search_not_configured")

    return _GateContext(
        session=session, lab_id=lab_id, class_id=class_id, exam_mode=exam_mode,
        allowed=allowed, attachments=attachments, version=version, replaced=replaced,
    )


def _resolve_agent_endpoint(llm_config: dict[str, Any]) -> Endpoint:
    agent = llm_config.get('agent_endpoint') or Endpoint(
        llm_config['agent_base_url'], llm_config['agent_api_key'], llm_config['agent_model'])
    if not agent.model or not agent.base_url:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, 'agent_model_not_configured')
    return agent


async def _build_research_context(
    db: AsyncSession,
    user: User,
    body: ChatStreamRequest,
    gate: _GateContext,
    llm_config: dict[str, Any],
    agent: Endpoint,
) -> _ResearchContext:
    """Load scope, history, attachments, rules, and model clients for the stream."""
    rule_texts = await rule_service.get_active_rule_texts(db, gate.class_id, gate.lab_id, user.id)
    context_limit = await context_tokens(agent.base_url, agent.model, agent.api_key)
    limits = llm_config['research_limits']
    deep = 'deep' in body.tools
    if deep:
        limits = deep_limits(limits)
    web = 'web' in body.tools
    # Server Python sandbox follows the teacher's `server_code` switch; the student's
    # `code` toggle only controls browser execution (or fallback when no server runner).
    run_code = gate.allowed['server_code'] if settings.PYTHON_RUNNER_URL else ('code' in body.tools)

    try:
        scope = await create_scope(db, user_id=user.id, session_id=body.session_id,
                                   exam_only=gate.exam_mode)
        exam_files = gate.exam_mode and bool(scope.snapshot_revisions)
        exam_no_files = gate.exam_mode and not exam_files

        # An attached course document narrows this turn's course search to that file.
        full_scope = scope
        attached_docs = {a['id'] for a in gate.attachments if a['kind'] == 'document'}
        if attached_docs:
            scope = replace(scope, snapshot_revisions=MappingProxyType({
                d: r for d, r in scope.snapshot_revisions.items() if str(d) in attached_docs}))

        research_factory = async_sessionmaker(db.bind, expire_on_commit=False)
        runs = ResearchRuns(research_factory)

        async def earlier_chat(session_id):
            history, _, _ = await runs.load_context(
                replace(full_scope, session_id=session_id), limit=HISTORY_MESSAGES)
            return history

        attachment_block, images, _, long_files = await agent_attachments.build(
            db, gate.attachments, storage_root=get_storage_root(), earlier_chat=earlier_chat)
        compact = (settings.CONTEXT_COMPACTION_ENABLED
                   and not gate.exam_mode and not attached_docs)
        loaded, earlier_citations, _ = await runs.load_context(
            scope, limit=HISTORY_MESSAGES, max_tokens=_history_budget(context_limit, limits),
            exclude_ids=gate.replaced, compact=compact)
        allow_ask = not await runs.last_answer_asked(scope.session_id, exclude_ids=gate.replaced)
    except DocumentNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, 'source_unavailable') from None

    teaching_rules = rule_service.teaching_rules_text(rule_texts)
    if exam_files:
        teaching_rules += (
            '\n\n[EXAM MODE]\nThe class is in exam mode: only the course files the '
            'teacher allowed for the exam are available. Use only these.'
        )

    embedder = _make_embed_fn(llm_config)

    async def embed_query(query: str):
        return (await embedder([query]))[0]

    is_student_live = (user.role == UserRole.student
                       and not gate.exam_mode and not gate.session.is_test)
    memory_on = bool(user.memory_enabled and is_student_live)
    about = agent_memory.about_context(user.about_me) if is_student_live else ''

    vlm = Endpoint(llm_config['vlm_base_url'], llm_config['vlm_api_key'], llm_config['vlm_model'])
    vision = (ResearchVision(vlm, timeout=llm_config['research_limits'].call_seconds)
              if vlm.model and vlm.base_url else None)

    return _ResearchContext(
        user_id=user.id, lab_id=gate.lab_id, class_id=gate.class_id,
        request_id=str(body.client_request_id or uuid.uuid4()),
        scope=scope, snapshot={str(k): str(v) for k, v in scope.snapshot_revisions.items()},
        exam_mode=gate.exam_mode, exam_no_files=exam_no_files,
        deep=deep, web=web, run_code=run_code, compact=compact,
        memory_on=memory_on, about=about, allow_ask=allow_ask,
        attachments=gate.attachments, version=gate.version,
        loaded=loaded, earlier_citations=earlier_citations,
        attachment_block=attachment_block, images=images, long_files=long_files,
        teaching_rules=teaching_rules, llm_config=llm_config,
        agent=agent, vlm=vlm, vision=vision, context_limit=context_limit,
        limits=limits, embedder=embedder, embed_query=embed_query,
        research_factory=research_factory,
    )


async def _prepare_stream_context(ctx: _ResearchContext, question: str) -> tuple[list[dict], str]:
    """Run compaction and student memory recall inside the SSE stream (covered by keep-alives)."""
    history = ctx.loaded
    if ctx.compact:
        history, _ = await agent_compaction.apply(
            ctx.research_factory, ctx.loaded,
            ResearchModel(ctx.agent) if ctx.loaded.dropped else None, ctx.snapshot)
    notes_block = ''
    if ctx.memory_on:
        try:
            async with ctx.research_factory() as notes_db:
                notes = await memory_service.for_recall(notes_db, ctx.user_id, ctx.class_id)
            vector = None
            if not agent_memory.all_fit(notes):
                vector = await ctx.embed_query(agent_memory.recall_query(history, question))
            notes_block = agent_memory.memory_context(notes, vector)
        except Exception as exc:  # A question never fails because of memory notes.
            logger.warning('Memory recall failed (%s)', type(exc).__name__)
    return history, '\n\n'.join(b for b in (ctx.about, notes_block) if b)


def _make_code_tools(ctx: _ResearchContext, queue: asyncio.Queue) -> agent_code.CodeTools | None:
    """Build the Python execution tool (server Pyodide or browser fallback), if enabled."""
    if not ctx.run_code:
        return None

    async def save_code_image(data: bytes, n: int) -> str | None:
        try:
            async with ctx.research_factory() as file_db:
                row = await chat_file_service.save(
                    file_db, root=get_storage_root(), user_id=ctx.user_id,
                    lab_id=ctx.lab_id, filename=f'python-{n}.png', data=data)
                row.session_id = ctx.scope.session_id
                await file_db.commit()
                return str(row.id)
        except Exception as exc:
            logger.warning('Code output image not saved (%s)', type(exc).__name__)
            return None

    def on_code_event(event: dict) -> None:
        queue.put_nowait(('code_output' if 'output' in event else 'code', event))

    server = agent_code.ServerPython(settings.PYTHON_RUNNER_URL) if settings.PYTHON_RUNNER_URL else None
    return agent_code.CodeTools(
        ctx.user_id, on_code_event, server=server,
        save_image=save_code_image, max_calls=ctx.limits.code_calls,
    )


async def _emit_post_answer_events(
    ctx: _ResearchContext, question: str, safe_history: list[dict], result: dict,
):
    """Best-effort post-answer work: first-turn title, background memory review, follow-ups.

    Failures here are logged and swallowed so a delivered answer never turns into an error.
    """
    title_model = ResearchModel(ctx.agent)
    try:
        title = await title_first_exchange(
            ctx.research_factory, ctx.scope.session_id, title_model, question, result['answer'])
    except Exception:
        logger.exception('Session title failed')
        title = None
    if title:
        yield _sse('title', {'session_id': str(ctx.scope.session_id), 'title': title})

    exchange = [*safe_history, {'role': 'user', 'content': question},
                {'role': 'assistant', 'content': result['answer']}]

    if ctx.memory_on and result.get('answer'):
        turns = 1 + sum(1 for m in safe_history if m['role'] == 'user')
        if agent_memory.due(turns):
            review = asyncio.create_task(agent_memory.review(
                ctx.research_factory, user_id=ctx.user_id, class_id=ctx.class_id,
                session_id=ctx.scope.session_id, model=title_model,
                embed=ctx.embedder, messages=exchange))
            _memory_reviews.add(review)
            review.add_done_callback(_memory_reviews.discard)

    if not ctx.exam_mode and not result.get('clarification') and result.get('message_id'):
        suggestions = None
        try:
            suggestions = await agent_follow_ups.generate(
                title_model, exchange, teaching_rules=ctx.teaching_rules)
            if suggestions:
                async with ctx.research_factory() as fdb:
                    await fdb.execute(
                        update(Message)
                        .where(Message.id == uuid.UUID(str(result['message_id'])))
                        .values(follow_ups=suggestions))
                    await fdb.commit()
        except Exception:
            logger.exception('Follow-up suggestions failed')
            suggestions = None
        if suggestions:
            yield _sse('follow_ups', {
                'message_id': str(result['message_id']), 'follow_ups': suggestions,
            }, ensure_ascii=False)


async def _stream_research_events(request: Request, ctx: _ResearchContext, question: str):
    """Drive preparation, persisted research execution, keep-alives, and post-answer SSE events."""
    queue: asyncio.Queue = asyncio.Queue()

    def on_phase(name: str) -> None:
        if name in _STREAMED_PHASES:
            queue.put_nowait(name)

    def on_draft(text: str | None) -> None:
        queue.put_nowait(('draft', text))

    def on_step(item: dict) -> None:
        queue.put_nowait(('step', item))

    def on_started(question_id: str) -> None:
        queue.put_nowait(('question', {'user_message_id': question_id}))

    yield _sse('status', {'phase': 'thinking', 'exam_mode': ctx.exam_mode})

    # 1. Context preparation (compaction + memory recall) with keep-alives.
    preparing = asyncio.create_task(_prepare_stream_context(ctx, question))
    try:
        while not preparing.done():
            done, _ = await asyncio.wait({preparing}, timeout=KEEPALIVE_SECONDS)
            if not done:
                if await request.is_disconnected():
                    return
                yield ": keep-alive\n\n"
        safe_history, memory_block = preparing.result()
    except Exception:
        logger.exception('Research request failed')
        yield _sse('error', {'detail': 'Research failed'})
        return
    finally:
        if not preparing.done():
            preparing.cancel()

    # 2. Launch the persisted research run and stream progress frames until completion.
    task = asyncio.create_task(run_persisted_research(
        scope=ctx.scope, question=question, client_request_id=ctx.request_id,
        attachments=ctx.attachments, version=ctx.version,
        model=ResearchModel(ctx.agent), model_name=ctx.agent.model,
        token_alpha=float(ctx.llm_config['token_alpha']),
        token_beta=float(ctx.llm_config['token_beta']),
        history=safe_history, earlier_citations=ctx.earlier_citations,
        teaching_rules=ctx.teaching_rules, research_note=DEEP_NOTE if ctx.deep else '',
        memory_context=memory_block, attachment_context=ctx.attachment_block, images=ctx.images,
        web_tools=WebTools(settings.WEB_SEARCH_URL) if ctx.web else None,
        code_tools=_make_code_tools(ctx, queue),
        file_tools=FileTools(ctx.long_files) if ctx.long_files else None,
        embed_fn=ctx.embed_query, rerank_fn=_make_rerank_fn(ctx.llm_config),
        embed_model=ctx.llm_config['embedding_model'],
        rerank_model=ctx.llm_config['rerank_model'],
        on_phase=on_phase, on_step=on_step, on_started=on_started, on_draft=on_draft,
        vision_fn=ctx.vision, vision_model=ctx.vlm.model, limits=ctx.limits,
        language_model=language_model(ctx.agent), context_tokens=ctx.context_limit,
        allow_ask=ctx.allow_ask, exam_no_files=ctx.exam_no_files,
        session_factory=ctx.research_factory,
    ))
    current_run = _running.get(ctx.scope.session_id)
    if current_run is None or current_run.done():
        _running[ctx.scope.session_id] = task

    last_sent = time.monotonic()
    try:
        while not task.done():
            if await request.is_disconnected():
                return  # finally cancels the run
            try:
                items = [await asyncio.wait_for(queue.get(), timeout=0.5)]
                while not queue.empty():
                    items.append(queue.get_nowait())
                for frame in _research_frames(items):
                    yield frame
                last_sent = time.monotonic()
            except asyncio.TimeoutError:
                if time.monotonic() - last_sent >= KEEPALIVE_SECONDS:
                    yield ": keep-alive\n\n"
                    last_sent = time.monotonic()

        if task.cancelled():
            yield _sse('error', {'detail': 'The answer was stopped', 'code': 'stopped'})
            return

        result = await task
        if result['status'] != 'finished':
            yield _sse('error', {'detail': 'Research did not finish'})
            return

        # 3. Emit the persisted answer, citations, completion metadata, and post-answer events.
        yield _sse(None, result['answer'])
        if result.get('clarification'):
            yield _sse('clarification', result['clarification'])
        yield _sse('citations', result['citations'])
        yield _sse('done', {
            'message_id': result['message_id'],
            'user_message_id': result.get('user_message_id'),
            'course_use': result.get('course_use'),
            'web_sources': result.get('web_sources'),
            'code_runs': result.get('code_runs'),
            'shown_pages': result.get('shown_pages'),
        }, ensure_ascii=False)

        async for frame in _emit_post_answer_events(ctx, question, safe_history, result):
            yield frame
    except RunConflict as exc:
        is_replaced = str(exc) == 'version_conflict'
        detail = ('This question was already replaced by a newer version' if is_replaced
                  else 'Another research request is already running')
        yield _sse('error', {'detail': detail, 'code': 'replaced' if is_replaced else 'busy'})
    except ResearchQuotaExceeded:
        yield _sse('error', {'detail': 'Daily token quota exceeded'})
    except Exception:
        logger.exception('Research request failed')
        yield _sse('error', {'detail': 'Research failed'})
    finally:
        if _running.get(ctx.scope.session_id) is task:
            del _running[ctx.scope.session_id]
        if not task.done():
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass


@router.post("/stream")
async def chat_stream(
    request: Request,
    body: ChatStreamRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Stream the research agent's answer as server-sent events."""
    gate = await _authorize_chat_request(db, current_user, body)
    llm_config = await _get_llm_config(db)
    agent = _resolve_agent_endpoint(llm_config)
    ctx = await _build_research_context(db, current_user, body, gate, llm_config, agent)
    return StreamingResponse(
        _stream_research_events(request, ctx, body.message),
        media_type='text/event-stream',
        headers={'Cache-Control': 'no-store', 'X-Accel-Buffering': 'no'},
    )


async def _own_session(db: AsyncSession, session_id: uuid.UUID, user: User) -> Session:
    session = (await db.execute(select(Session).where(
        Session.id == session_id, Session.user_id == user.id,
        Session.is_deleted.is_(False)))).scalar_one_or_none()
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found")
    return session


@router.get("/sessions/{session_id}/state")
async def session_state(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """For a page that shows this conversation (another window may ask too):
    whether an answer is being written, how many current questions it has and
    the last one's id (a page that shows something else loads it again)."""
    await _own_session(db, session_id, current_user)
    task = _running.get(session_id)
    current = (Message.session_id == session_id, Message.sender == SenderType.user,
               Message.superseded_at.is_(None))
    questions = await db.scalar(select(func.count()).select_from(Message).where(*current))
    last = await db.scalar(select(Message.id).where(*current).order_by(Message.created_at.desc()).limit(1))
    return {"running": task is not None and not task.done(), "questions": questions or 0,
            "last_question_id": str(last) if last else None}


@router.post("/sessions/{session_id}/stop")
async def stop_session_answer(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Stop the answer being written in this conversation, from any window.
    The run ends as when its own window stops it (cancelled, nothing saved
    for the answer); that window is told with an error event, code 'stopped'."""
    await _own_session(db, session_id, current_user)
    task = _running.get(session_id)
    if task is None or task.done():
        return {"stopped": False}
    task.cancel()
    return {"stopped": True}


@router.get("/sessions/{session_id}/history-start")
async def history_start_of_session(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Where the history of the next question would start, for the line the
    chat page draws: ``seen_from`` is the first message still sent (None when
    none is), ``hidden`` how many earlier messages no longer are. The same rule
    as /stream (the safe history, then agent/history.history_start)."""
    session = (await db.execute(select(Session).where(
        Session.id == session_id, Session.user_id == current_user.id,
        Session.is_deleted.is_(False), visible_in_exam()))).scalar_one_or_none()
    if session is None or session.lab_id is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found")
    exam_mode = bool(await db.scalar(select(Class.exam_mode).join(Lab, Lab.class_id == Class.id)
                                     .where(Lab.id == session.lab_id)))
    llm_config = await _get_llm_config(db)
    agent = Endpoint(llm_config['agent_base_url'], llm_config['agent_api_key'], llm_config['agent_model'])
    context = await context_tokens(agent.base_url, agent.model, agent.api_key) if agent.base_url else None
    try:
        scope = await create_scope(db, user_id=current_user.id, session_id=session_id,
                                   exam_only=exam_mode)
        runs = ResearchRuns(async_sessionmaker(db.bind, expire_on_commit=False))
        history, _, hidden = await runs.load_context(
            scope, limit=HISTORY_MESSAGES,
            max_tokens=_history_budget(context, llm_config['research_limits']))
    except DocumentNotFound:
        raise HTTPException(404, 'source_unavailable') from None
    if not hidden:
        return {"seen_from": None, "hidden": 0}
    return {"seen_from": history[0]['id'] if history else None, "hidden": hidden}


@router.post("/code/{call_id}", status_code=204)
async def code_result(
    call_id: str,
    body: CodeResultRequest,
    current_user: User = Depends(get_current_user),
) -> None:
    """The browser's output of one Python run (agent/tools/code.py): only the
    person whose question asked for it, while the run still waits."""
    if not agent_code.deliver(call_id, current_user.id, body.model_dump()):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "code_run_not_waiting")


@router.post("/messages/{message_id}/citation-opened", status_code=204)
async def citation_opened(
    message_id: uuid.UUID,
    body: CitationOpenedRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """The page opened a cited page of an answer: one row in citation_opens.
    Only for an answer of the user's own session that cites that file."""
    cited = await db.scalar(
        select(MessageCitation.id)
        .join(Message, Message.id == MessageCitation.message_id)
        .join(Session, Session.id == Message.session_id)
        .where(MessageCitation.message_id == message_id, MessageCitation.document_id == body.document_id,
               Session.user_id == current_user.id)
        .limit(1))
    if cited is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "citation_not_found")
    db.add(CitationOpen(user_id=current_user.id, message_id=message_id,
                        document_id=body.document_id, page_no=body.page_no))
    await db.commit()


@router.post("/messages/{message_id}/feedback")
async def rate_message(
    message_id: uuid.UUID,
    body: MessageFeedbackRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Thumbs up/down on an assistant message. A student may only rate a
    message in a session they own."""
    message = (await db.execute(
        select(Message)
        .join(Session, Message.session_id == Session.id)
        .where(Message.id == message_id, Session.user_id == current_user.id)
    )).scalar_one_or_none()
    if message is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Message not found"
        )
    message.feedback = MessageFeedback(body.feedback.value)
    await db.commit()
    return {"message_id": message_id, "feedback": body.feedback.value}
