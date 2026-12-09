"""Course tools execution: budget enforcement, read cache, and verified evidence.

Handle schemas and compact text rendering live in ``course_view.py`` and are
re-exported here so callers only need to import ``course.py``.
"""
from __future__ import annotations

import asyncio
import time
from uuid import UUID

from backend.app.agent.evidence import EvidenceStore
from backend.app.agent.result import ResearchQuotaExceeded, ResearchRunStopped
from backend.app.agent.tools.course_view import (  # noqa: F401  (re-exported)
    DESCRIPTIONS,
    LOCATION,
    READ_PAGES,
    VIEW_SCHEMAS,
    GrepView,
    HandleError,
    OpenView,
    ReadView,
    SearchView,
    ShowPageView,
    ToolView,
    ViewArgs,
    ViewImageView,
    _page_furniture,
    _snippet_text,
    error_text,
)
from backend.app.services import failure_log

GREP_ALL_MATCHES = 20
MAX_SHOWN_PAGES = 2


# ===================================================================
# CourseTools: budget enforcement, read cache, and evidence tracking
# ===================================================================


class CourseTools:
    """The course tools of one research run, with handles, budget and evidence."""

    def __init__(self, tools, *, max_tool_calls=8, research_seconds=45.0, max_visual_calls=2,
                 first_evidence=1):
        # tools: ResearchTools (or a test double with the same methods).
        self.tools, self.scope = tools, tools.scope
        self.max_tool_calls, self.research_seconds = max_tool_calls, research_seconds
        self.max_visual_calls = max_visual_calls
        self.evidence = EvidenceStore(self.scope.snapshot_revisions, first_number=first_evidence)
        self.trace: list[dict] = []
        self.started = time.monotonic()
        self.visual_calls = 0
        self._inflight_visual = 0
        self.view: ToolView | None = None
        self._read_pages: dict[tuple[str, str], dict] = {}
        self._read_blocks: dict[tuple[str, str], dict] = {}
        self._seen_read_pages: set[tuple[str, str]] = set()
        self.shown_pages: list[dict] = []

    async def check_access(self, document_ids=()) -> None:
        """The session is live and each document still readable (tools.check_access)."""
        await self.tools.check_access(document_ids)

    async def _load_view(self) -> 'ToolView':
        """The run's files and handles, read once."""
        if self.view is None:
            self.view = ToolView(await self.tools.page_index())
        return self.view

    def state(self):
        """The run's tool record: trace, evidence and handles (JSON-ready)."""
        return {'run_id': str(self.scope.run_id), 'tool_calls': len(self.trace), 'trace': self.trace,
                'evidence': [{**e.citation(), 'content': e.content} for e in self.evidence.all()],
                'handles': self.view and {
                    'documents': self.view.documents, 'filenames': self.view.filenames,
                    'blocks': self.view.blocks,
                    'images': self.view.images,
                    'cursors': {h: tool for h, (tool, _) in self.view.cursors.items()}}}

    def _ids(self, name, result, document_id):
        """Evidence ID of each returned item, in item order; None if not registered."""
        if name == 'read':
            self.evidence.add_read(document_id, result)
            by_key = {(e.page_id, e.block_id, e.start, e.end, e.content): e.id
                      for e in self.evidence.all() if e.document_id == document_id}
            ids = []
            for item in result.get('items', []):
                try:
                    key = (UUID(item['page']['page_id']), UUID(item['block_id']),
                           item['range']['start'], item['range']['end'], item['content'])
                except (KeyError, TypeError, ValueError):
                    key = None
                ids.append(by_key.get(key))
            return ids
        if name == 'view_image':
            self.evidence.add_visual(result)
            by_key = {(e.asset_id, e.content): e.id for e in self.evidence.all() if e.origin == 'live_visual'}
            return [by_key.get((item.get('asset_id'), item.get('content'))) for item in result.get('items', [])]
        return []

    def _limit_error(self, name, tick):
        if len(self.trace) > self.max_tool_calls or tick - self.started > self.research_seconds:
            return {'ok': False, 'error': {'code': 'research_budget_exhausted'},
                    'hint': 'Finish with the verified evidence already returned; do not call another tool.'}
        if name == 'view_image' and self.visual_calls + self._inflight_visual >= self.max_visual_calls:
            return {'ok': False, 'error': {'code': 'visual_budget_exhausted'}}
        return None

    def refuse(self, name: str, model_arguments, result: dict) -> dict:
        """Record a call that did not run (not a readable course tool call, or
        arguments that cannot be translated); it takes a slot."""
        row = {'event': 'tool', 'name': name, 'arguments': None,
               'model_arguments': model_arguments, 'dispatched': False,
               'ok': False, 'result': result, 'elapsed_seconds': 0.0}
        self.trace.append(row)
        return row

    async def document_count(self) -> int:
        """How many course documents this run can read."""
        return len((await self._load_view()).documents)

    async def catalogue(self) -> str:
        """The course documents of this run with their handles (ToolView.catalogue)."""
        return (await self._load_view()).catalogue()

    def _remember_read(self, raw_args: dict, result: dict) -> None:
        """Remember pages and blocks returned in full so repeated reads do not
        re-query or re-inject duplicate text into the conversation."""
        doc_id = str(raw_args['document_id'])
        items = result.get('items') or []
        ids = result.get('item_evidence_ids') or []
        page_ref = result.get('page') or (items[0].get('page') if items else None)
        if page_ref and page_ref.get('page_id'):
            self._seen_read_pages.add((doc_id, str(page_ref['page_id'])))
        if raw_args.get('page_id'):
            self._seen_read_pages.add((doc_id, str(raw_args['page_id'])))
        page_img = (self.view.image(page_ref['preview_asset_id'], page_ref['page_id'])
                    if page_ref and page_ref.get('preview_asset_id') else None)

        for idx, item in enumerate(items):
            if _page_furniture(item):
                continue
            block_id = item.get('block_id')
            if not block_id:
                continue
            complete = item.get('returned_complete_block')
            if complete is None:
                rng = item.get('range') or {}
                length = item.get('block_length')
                complete = (rng.get('start') == 0 and length is not None and rng.get('end') == length)
            if not complete:
                continue
            item_page = item.get('page') or page_ref
            item_page_id = item_page.get('page_id') if item_page else None
            item_page_img = (self.view.image(item_page['preview_asset_id'], item_page_id)
                             if item_page and item_page.get('preview_asset_id') else page_img)
            images = [self.view.image(a['asset_id']) for a in item.get('assets') or [] if a.get('asset_id')]
            self._read_blocks[(doc_id, str(block_id))] = {
                'handle': self.view.block(doc_id, block_id, item_page_id),
                'evidence_id': ids[idx] if idx < len(ids) else None,
                'kind': item.get('type'),
                'images': images,
                'page_image': item_page_img,
                'incomplete_source': item.get('source_completeness') not in (None, 'complete'),
            }

        if (raw_args.get('page_id') and not raw_args.get('cursor')
                and not result.get('truncated') and not result.get('next_cursor')):
            page_id = str(raw_args['page_id'])
            self._read_pages[(doc_id, page_id)] = {
                'handle': self.view.page(page_id, doc_id),
                'evidence_ids': list(dict.fromkeys(i for i in ids if i)),
                'page_image': page_img,
            }

    def _cached_read(self, name: str, raw_args: dict) -> str | None:
        """Short pointer when a page or block was already returned in full."""
        if name != 'read' or any(k in raw_args for k in ('cursor', 'start', 'end')):
            return None
        doc_id = str(raw_args['document_id'])
        if 'page_id' in raw_args:
            info = self._read_pages.get((doc_id, str(raw_args['page_id'])))
            if not info:
                return None
            ev = ', '.join(f'[{i}]' for i in info['evidence_ids'][:8])
            if len(info['evidence_ids']) > 8:
                ev += ', …'
            cite = f' ({ev})' if ev else ''
            img = f' Use view_image on {info["page_image"]} to inspect a figure.' if info['page_image'] else ''
            return f'already read {info["handle"]} in full above{cite}; do not re-read.{img}'
        if 'block_id' in raw_args:
            info = self._read_blocks.get((doc_id, str(raw_args['block_id'])))
            if not info:
                return None
            cite = f' ([{info["evidence_id"]}])' if info['evidence_id'] else ''
            if info['kind'] == 'figure' or info['incomplete_source'] or info['images']:
                target = ', '.join(info['images']) or info['page_image']
                img = f' Use view_image on {target} to inspect the figure.' if target else ''
            else:
                img = ''
            return f'already read {info["handle"]} in full above{cite}; do not re-read.{img}'
        return None

    @staticmethod
    def _fail_row(row: dict, err: dict) -> tuple[str, bool]:
        row['ok'], row['result'] = False, err
        row['view'] = text = error_text(err)
        return text, False

    def _show_page(self, raw_args: dict, arguments: dict) -> tuple[str, bool]:
        """Record a read course slide to display below the answer (zero VLM cost)."""
        row = {'event': 'tool', 'name': 'show_page', 'arguments': raw_args,
               'model_arguments': arguments, 'dispatched': False, 'elapsed_seconds': 0.0}
        self.trace.append(row)
        limit = self._limit_error('show_page', time.monotonic())
        if limit is not None:
            return self._fail_row(row, limit)

        doc_id, page_id, page_no = raw_args['document_id'], raw_args['page_id'], raw_args['page_no']
        handle = self.view.page(page_id, doc_id)
        if (doc_id, page_id) not in self._seen_read_pages:
            return self._fail_row(row, {
                'ok': False,
                'error': {'code': 'invalid_arguments',
                          'message': f'read {handle} before showing it to the student'},
            })
        rev_id = self.scope.snapshot_revisions.get(UUID(doc_id))
        if rev_id is None:
            return self._fail_row(row, {'ok': False, 'error': {'code': 'not_found'}})

        caption = raw_args.get('caption')
        for existing in self.shown_pages:
            if existing['document_id'] == doc_id and existing['page_no'] == page_no:
                if caption:
                    existing['caption'] = caption
                row['ok'], row['result'] = True, {'ok': True, 'already_shown': True}
                row['view'] = text = f'already showing {handle} below the answer.'
                return text, True
        if len(self.shown_pages) >= MAX_SHOWN_PAGES:
            return self._fail_row(row, {
                'ok': False,
                'error': {'code': 'show_page_limit',
                          'message': f'at most {MAX_SHOWN_PAGES} course pages per answer'},
            })

        filename = self.view.filenames.get(doc_id, 'unknown document')
        entry = {'document_id': doc_id, 'revision_id': str(rev_id), 'filename': filename,
                 'page_no': page_no, 'caption': caption}
        self.shown_pages.append(entry)
        row['ok'], row['result'] = True, {'ok': True, 'shown_page': entry}
        row['view'] = text = f'shown {handle} · {filename} · page {page_no} (will appear below your answer)'
        return text, True

    def _call_cached_read(self, name: str, raw: dict, arguments: dict, cached: str) -> tuple[str, bool]:
        """Record a budget slot for an already-read page/block and return the short pointer."""
        row = {'event': 'tool', 'name': name, 'arguments': raw,
               'model_arguments': arguments, 'dispatched': False,
               'cached': True, 'elapsed_seconds': 0.0}
        self.trace.append(row)
        limit = self._limit_error(name, time.monotonic())
        if limit is not None:
            row['ok'], row['result'] = False, limit
            row['view'] = text = self.view.render(name, raw, limit)
            return text, False
        row['ok'], row['result'] = True, {'ok': True, 'cached': True}
        row['view'] = cached
        return cached, True

    async def call(self, name: str, arguments: dict) -> tuple[str, bool]:
        """One model call with handles: translate, execute, render compact text."""
        await self._load_view()
        pages = (arguments or {}).get('pages') if name == 'read' else None
        if (isinstance(pages, list) and 1 <= len(pages) <= READ_PAGES and all(isinstance(p, str) for p in pages)
                and not set(arguments) - {'pages', 'document'}):
            # Batch read: fan out into one read per unique page (each uses a budget slot).
            document = {'document': arguments['document']} if 'document' in arguments else {}
            done = [await self.call('read', {**document, 'page': page}) for page in dict.fromkeys(pages)]
            return '\n\n'.join(text for text, _ in done), any(ok for _, ok in done)

        name, arguments = self.view.follow_cursor(name, arguments)
        try:
            raw = self.view.translate(name, arguments)
        except HandleError as exc:
            # A refused call still takes a tool slot; past the budget report exhaustion.
            row = self.refuse(name, arguments, None)
            row['result'] = result = self._limit_error(name, time.monotonic()) or {
                'ok': False, 'error': {'code': 'invalid_arguments', 'message': str(exc)}}
            raw = {}
        else:
            if name == 'show_page':
                return self._show_page(raw, arguments)
            cached = self._cached_read(name, raw)
            if cached is not None:
                return self._call_cached_read(name, raw, arguments, cached)
            result, row = await self._execute_with_row(name, raw, model_arguments=arguments)

        row['view'] = text = self.view.render(name, raw, result)
        if name == 'read' and result.get('ok'):
            self._remember_read(raw, result)
        return text, bool(result.get('ok'))

    async def _grep_all(self, arguments: dict) -> dict:
        """grep over every document of the run as one tool call: the first
        GREP_ALL_MATCHES matches in document order, which documents have more,
        and which could not be searched (failed_in). Only when every document
        failed is the call itself a failure."""
        items, more_in, failed_in, failure = [], [], [], None
        for document_id in arguments['documents']:
            result = await self.tools.execute('grep', {
                'document_id': document_id, 'pattern': arguments['pattern'],
                'case_sensitive': arguments['case_sensitive']})
            if not result.get('ok'):
                failure = failure or result
                failed_in.append(document_id)
                continue
            found = [{**item, 'document_id': document_id} for item in result.get('items') or []]
            room = GREP_ALL_MATCHES - len(items)
            items.extend(found[:max(room, 0)])
            if len(found) > room or result.get('next_cursor'):
                more_in.append(document_id)
        if failure and len(failed_in) == len(arguments['documents']):
            return failure
        return {'ok': True, 'issues': [], 'items': items, 'more_in': more_in, 'failed_in': failed_in}

    async def execute(self, name: str, arguments: dict):
        """One call with backend arguments (UUIDs), counted in the budget."""
        result, _ = await self._execute_with_row(name, arguments)
        return result

    async def _execute_with_row(self, name: str, arguments: dict, *, model_arguments=None):
        """Execute one tool call and return ``(result, trace_row)`` safely under concurrency."""
        tick = time.monotonic()
        row = {'event': 'tool', 'name': name, 'arguments': arguments, 'dispatched': False}
        if model_arguments is not None:
            row['model_arguments'] = model_arguments
        self.trace.append(row)
        reserved_visual = False
        try:
            result = self._limit_error(name, tick)
            if result is None:
                row['dispatched'] = True
                if name == 'view_image':
                    self._inflight_visual += 1
                    reserved_visual = True
                    # A vision call may take the whole call time. It must end
                    # with the research time: the rest of the run is for the answer.
                    left = self.started + self.research_seconds - time.monotonic()
                    try:
                        result = await asyncio.wait_for(self.tools.execute(name, arguments), max(left, 0.1))
                    except TimeoutError:
                        result = {'ok': False, 'error': {'code': 'vision_timeout'},
                                  'hint': 'The research time is over; answer with the evidence '
                                          'already returned.'}
                elif name == 'grep' and 'documents' in arguments:
                    result = await self._grep_all(arguments)
                else:
                    result = await self.tools.execute(name, arguments)
                # Only an observation uses the visual budget; a failed call
                # still takes a tool slot.
                if name == 'view_image' and result.get('ok'):
                    self.visual_calls += 1
                elif name == 'view_image' and str((result.get('error') or {}).get('code', '')).startswith('vision_'):
                    failure_log.record('vision', result['error']['code'])
                if result.get('ok'):
                    ids = self._ids(name, result, UUID(arguments['document_id']) if name == 'read' else None)
                    if any(ids):
                        result = {**result, 'evidence_ids': list(dict.fromkeys(i for i in ids if i)),
                                  'item_evidence_ids': ids}
            row['ok'], row['result'] = result.get('ok', False), result
            return result, row
        except (ResearchQuotaExceeded, ResearchRunStopped):
            # The student's quota or the run ended: stop the run, not just this tool.
            row['ok'], row['error'] = False, 'run_stopped'
            raise
        except Exception as exc:
            row['ok'], row['error'] = False, type(exc).__name__
            failure_log.record('tool_' + name, type(exc).__name__)
            result = {'ok': False, 'error': {'code': 'tool_failed', 'type': type(exc).__name__}}
            row['result'] = result
            return result, row
        finally:
            if reserved_visual:
                self._inflight_visual -= 1
            row['elapsed_seconds'] = time.monotonic() - tick
