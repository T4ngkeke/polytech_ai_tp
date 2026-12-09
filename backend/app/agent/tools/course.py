"""Course tools as the research model sees and uses them.

ResearchTools (access.py) authorizes and reads; its results are full reader
envelopes, built for the API, the review UI and citation audit. A model needs
much less: the text, its evidence ID, the page, and where it can go next.

CourseTools is the one object a research run talks to:
  - ToolView gives the model short run-local handles (d1, d1.p20, b3, a2, c1)
    instead of UUIDs and opaque cursors, translates them back before a tool
    runs, and renders each result as compact text;
  - CourseTools.call enforces the run's tool budget, registers verified
    evidence (E1, E2, ...) from read and view_image, and keeps a trace with
    the complete envelope. Evidence and citations are built from that trace,
    never from the rendered text.

Handles:
  d1        a document of the scope, ordered by filename
  d1.p20    PDF page 20 of d1 (d1.o5 for a page without a verified PDF number)
  d1.p20.b3 a block seen in an earlier result (b3 and d1.b3 are accepted too)
  a2        an image: a figure asset or a page preview
  c1        a continuation of an earlier open/read/grep
"""
from __future__ import annotations

import asyncio
import re
import time
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictStr, ValidationError, model_validator

from backend.app.agent.evidence import EvidenceStore
from backend.app.agent.result import ResearchQuotaExceeded, ResearchRunStopped
from backend.app.agent.tools.access import Kind
from backend.app.services import failure_log


# ===================================================================
# Model-facing tool argument schemas (short handles, not UUIDs)
# ===================================================================


class ViewArgs(BaseModel):
    model_config = ConfigDict(extra='forbid')


class SearchView(ViewArgs):
    query: StrictStr = Field(min_length=1, max_length=500)
    document: StrictStr | None = Field(default=None, description='Optional document handle, e.g. d1.')
    kind: Kind | None = None


class OpenView(ViewArgs):
    document: StrictStr | None = Field(default=None, description='Document handle, e.g. d1.')
    page: StrictStr | None = Field(default=None, description='Start at this page handle, e.g. d1.p20.')
    cursor: StrictStr | None = Field(default=None, description='Continuation handle, e.g. c1.')

    @model_validator(mode='after')
    def one_start(self):
        if self.cursor and (self.document or self.page):
            raise ValueError('give either cursor alone, or document and/or page')
        if not (self.cursor or self.document or self.page):
            raise ValueError('give a document, a page or a cursor')
        return self


# Pages one read call may name (pages=[...]); each counts as one tool call.
# On 2026-12-01 "what is this lesson about?" read 13 pages one per model turn,
# about 2 s of model time each, though the prompt asked to read them together.
READ_PAGES = 5


class ReadView(ViewArgs):
    # document is redundant with a page or block handle; models often add it.
    document: StrictStr | None = Field(default=None, description='Optional; the document of the page or block.')
    page: StrictStr | None = Field(default=None, description='Page handle, e.g. d1.p20.')
    pages: list[StrictStr] | None = Field(default=None, min_length=1, max_length=READ_PAGES,
                                          description='Several page handles read in one call, '
                                          'e.g. ["d1.p20", "d1.p21"].')
    block: StrictStr | None = Field(default=None, description='Block handle, e.g. d1.p20.b3.')
    start: int | None = Field(default=None, ge=0, strict=True, description='Block reads only.')
    end: int | None = Field(default=None, ge=0, strict=True, description='Block reads only.')
    cursor: StrictStr | None = Field(default=None, description='Continuation handle, e.g. c1.')

    @model_validator(mode='after')
    def one_target(self):
        # block="d1.p20.b3" with page="d1.p20" names one target twice: read the block.
        if self.block and self.page and self.block.strip().startswith(self.page.strip() + '.'):
            self.page = None
        if sum(x is not None for x in (self.page, self.pages, self.block, self.cursor)) != 1:
            raise ValueError('give exactly one of page, pages, block or cursor; '
                             'a block on a page is written block="d1.p20.b3"')
        if (self.start is not None or self.end is not None) and self.block is None:
            raise ValueError('start and end only work with block')
        if self.document and self.cursor:
            raise ValueError('a cursor needs no document')
        return self


class GrepView(ViewArgs):
    document: StrictStr | None = Field(default=None, description='Document handle, e.g. d1; '
                                       'without it, every course document is searched.')
    pattern: StrictStr | None = Field(default=None, min_length=1, max_length=200)
    case_sensitive: StrictBool = False
    cursor: StrictStr | None = Field(default=None, description='Continuation handle, e.g. c1.')

    @model_validator(mode='after')
    def query_or_cursor(self):
        if self.cursor and (self.document or self.pattern):
            raise ValueError('give either cursor alone, or a pattern')
        if not self.cursor and not self.pattern:
            raise ValueError('give a pattern')
        return self


class ViewImageView(ViewArgs):
    image: StrictStr = Field(description='Image handle, e.g. a2.')
    question: StrictStr = Field(min_length=1, max_length=500)


class ShowPageView(ViewArgs):
    page: StrictStr = Field(description='Page handle already read in this run, e.g. d1.p20.')
    caption: StrictStr | None = Field(default=None, max_length=160,
                                      description='Short caption in the student\'s language explaining what to look at on this slide.')


VIEW_SCHEMAS: dict[str, type[ViewArgs]] = {
    'search': SearchView, 'open': OpenView,
    'read': ReadView, 'grep': GrepView, 'show_page': ShowPageView, 'view_image': ViewImageView,
}

DESCRIPTIONS = {
    'search': 'Find relevant course PDF locations using the course\'s own terms, in its language. Results are leads, not verified evidence. Read promising pages or blocks before citing them. Reformulate if necessary.',
    'open': 'List the pages of a course PDF with a short summary each, from its start or from a page handle. Use the returned cursor to continue.',
    'read': 'Read verified course text of one page (page="d1.p20"), of up to 5 pages at once (pages=["d1.p20", "d1.p21"]; each counts as one call) or of one block (block="d1.p20.b3"), or continue with a cursor (cursor="c1"); give exactly one of them. start/end apply only to block reads. Do not re-read a page or a block on a page already read in full (use view_image on its image handle to inspect a figure). Each returned line starts with its evidence ID, cite it as [E1]. A read can be incomplete; follow the cursor it names.',
    'grep': 'Find a literal pattern in one course document, or in all of them without a document; returns blocks to read. Matches are leads; read them before citing.',
    'show_page': 'Display a course slide image below your answer so the student sees a key diagram, schema, or formula table directly (at most 2 per answer, instant, zero vision cost). Use only on a page you already read that contains a helpful figure, diagram, or summary table — never for plain text pages.',
    'view_image': 'Ask a vision model a narrow question about an image handle (a figure or a page image). The answer is visual evidence with uncertainties, not native PDF text.',
}


GREP_ALL_MATCHES = 20
MAX_SHOWN_PAGES = 2


class HandleError(ValueError):
    pass


# A block is shown as d4.p9.b4. Models also write b4, d4.b4 or "d4.p9 b4";
# every part that is given must match where the block was shown.
LOCATION = re.compile(r'(?:(?P<doc>d\d+)(?:\.(?P<page>[pox]\d+))?)?'
                      r'(?:\s*\.?\s*(?:block\s*)?(?P<block>b\d+))?')


def _page_furniture(item) -> bool:
    """A footer number or logo residue. Ingestion also files some real
    annotations as navigation (SQL p.21), so only very short ones are hidden."""
    text = (item.get('content') or '').strip()
    return item.get('type') == 'navigation' and (len(text) <= 3 or text.isdigit())


def _snippet_text(snippet) -> str:
    """A search snippet; one found in a picture description says whose it is.
    A table part shows its rows as plain text with the header, not its HTML."""
    text = snippet.get('search_text') or snippet.get('content', '')
    if snippet.get('description_by'):
        note = 'unchecked ' if snippet.get('description_checked') is False else ''
        text = f'({note}picture description by {snippet["description_by"]}) {text}'
    return text


def error_text(result: dict) -> str:
    """A failed tool call as the model sees it: 'error: code (message)' and a hint."""
    error = result.get('error') or {}
    text = 'error: ' + str(error.get('code') or 'tool_failed')
    if error.get('message') and error.get('message') != error.get('code'):
        text += f' ({error["message"]})'
    if result.get('hint'):
        text += '\n' + result['hint']
    return text


# ===================================================================
# ToolView: run-local handle mapping & compact text rendering
# ===================================================================


class ToolView:
    """Run-local handles and the compact rendering of one run's results."""

    def __init__(self, index: dict):
        # index: {document_id: {'filename': str, 'pages': [{'page_id', 'pdf_page_no'}, ...],
        #         'lab_name': name of this lab for a file of the lab, None for a class file}}.
        # The lab's files get the first handles.
        self.documents: dict[str, str] = {}          # d1 -> document_id
        self.lab_names: dict[str, str | None] = {}   # document_id -> lab name, None for a class file
        self.filenames: dict[str, str] = {}          # document_id -> filename
        self.pages: dict[str, tuple[str, str]] = {}  # d1.p20 -> (document_id, page_id)
        self.page_handles: dict[str, str] = {}       # page_id -> d1.p20
        self.page_numbers: dict[tuple[str, str], int] = {}  # (document_id, page_id) -> pdf_page_no
        self.neighbours: dict[str, tuple[str | None, str | None, int, int]] = {}
        self.doc_pages: dict[str, list[str]] = {}    # d1 -> [d1.p1, d1.p2, …]
        for number, (document_id, entry) in enumerate(
                sorted(index.items(), key=lambda kv: (not kv[1].get('lab_name'), kv[1]['filename'], kv[0])), 1):
            doc = f'd{number}'
            self.documents[doc] = document_id
            self.filenames[document_id] = entry['filename']
            if 'lab_name' in entry:
                self.lab_names[document_id] = entry['lab_name']
            handles = []
            for position, page in enumerate(entry['pages'], 1):
                handle = f'{doc}.p{page["pdf_page_no"]}' if page.get('pdf_page_no') else f'{doc}.o{position}'
                self.pages[handle] = (document_id, page['page_id'])
                self.page_handles[page['page_id']] = handle
                if page.get('pdf_page_no'):
                    self.page_numbers[(document_id, page['page_id'])] = int(page['pdf_page_no'])
                handles.append(handle)
            for position, handle in enumerate(handles):
                self.neighbours[handle] = (handles[position - 1] if position else None,
                                           handles[position + 1] if position + 1 < len(handles) else None,
                                           position + 1, len(handles))
            self.doc_pages[doc] = handles
        self.doc_handles = {v: k for k, v in self.documents.items()}
        self.blocks: dict[str, tuple[str, str]] = {}   # b3 -> (document_id, block_id)
        self.block_handles: dict[str, str] = {}
        self.block_pages: dict[str, str] = {}          # b3 -> d1.p20, where it was shown
        self.images: dict[str, tuple[str, str | None]] = {}  # a2 -> (asset_id, page_id for a preview)
        self.image_handles: dict[tuple[str, str | None], str] = {}
        self.cursors: dict[str, tuple[str, dict]] = {}  # c1 -> (tool, raw arguments with cursor)

    def catalogue(self, limit: int = 40) -> str:
        """The run's documents for the prompt, one line each: 'd1 file.pdf (27 pages)'.
        A document whose parts have no PDF page number names its handles, which
        are not dN.pK: 'd3 cours.odp (12 parts, d3.o1–d3.o12)'. When the index
        says where each file belongs, the files of this lab come first under
        their own heading, then the class files (shared by every lab)."""
        def size(doc):
            handles = self.doc_pages[doc]
            if all('.p' in h for h in handles):
                return f'{len(handles)} pages'
            return f'{len(handles)} parts, {handles[0]}–{handles[-1]}'
        lines = []
        section = None
        for doc, document_id in list(self.documents.items())[:limit]:
            if document_id in self.lab_names:
                lab = self.lab_names[document_id]
                heading = (f'Files of this TP ({lab}):' if lab
                           else 'Class files (shared by every TP of the class):')
                if heading != section:
                    lines.append(heading)
                    section = heading
            lines.append(f'{doc} {self.filenames[document_id]} ({size(doc)})')
        if len(self.documents) > limit:
            lines.append(f'… and {len(self.documents) - limit} more files; search finds them.')
        return '\n'.join(lines)

    # -- handles -------------------------------------------------------------

    def _doc(self, handle):
        if handle not in self.documents:
            raise HandleError(f'unknown document {handle!r}; use one of {", ".join(self.documents) or "none"}')
        return self.documents[handle]

    def _location(self, handle):
        match = LOCATION.fullmatch(handle.strip())
        if not match:
            return None, None, None
        page = f'{match["doc"]}.{match["page"]}' if match['page'] else None
        return match['doc'], page, match['block']

    def _page(self, handle):
        _, page, block = self._location(handle)
        if page in self.pages and (block is None or self.block_pages.get(block) == page):
            return self.pages[page]
        raise HandleError(f'unknown page {handle!r}; page handles look like d1.p20')

    def _block(self, handle):
        doc, page, block = self._location(handle)
        if (block in self.blocks and (doc is None or self.documents.get(doc) == self.blocks[block][0])
                and (page is None or self.block_pages.get(block) == page)):
            return self.blocks[block]
        raise HandleError(f'unknown block {handle!r}; use a block handle such as d1.p20.b3 from an earlier result')

    def block(self, document_id, block_id, page_id=None) -> str:
        key = (str(document_id), str(block_id))
        if key[1] not in self.block_handles:
            handle = f'b{len(self.blocks) + 1}'
            self.blocks[handle] = key
            self.block_handles[key[1]] = handle
        handle = self.block_handles[key[1]]
        if page_id:
            self.block_pages[handle] = self.page(page_id, document_id)
        return f'{self.block_pages[handle]}.{handle}' if handle in self.block_pages else handle

    def image(self, asset_id, page_id=None) -> str:
        key = (str(asset_id), str(page_id) if page_id else None)
        if key not in self.image_handles:
            handle = f'a{len(self.images) + 1}'
            self.images[handle] = key
            self.image_handles[key] = handle
        return self.image_handles[key]

    def page(self, page_id, document_id=None) -> str:
        page_id = str(page_id)
        if page_id not in self.page_handles:
            # Not in the index (should not happen for a frozen scope); keep it addressable.
            doc = self.doc_handles.get(str(document_id), 'd?')
            handle = f'{doc}.x{len(self.pages) + 1}'
            self.pages[handle] = (str(document_id), page_id)
            self.page_handles[page_id] = handle
        return self.page_handles[page_id]

    def _cursor(self, tool, raw_args, cursor) -> str | None:
        if not cursor:
            return None
        handle = f'c{len(self.cursors) + 1}'
        # A read cursor stays bound to its page or block; an open cursor carries
        # its position itself and refuses a second anchor.
        dropped = ('cursor', 'start', 'end') + (('page_id', 'block_id') if tool == 'open' else ())
        self.cursors[handle] = (tool, {**{k: v for k, v in raw_args.items() if k not in dropped},
                                       'cursor': cursor})
        return handle

    def follow_cursor(self, name: str, arguments: dict) -> tuple[str, dict]:
        """A cursor of this run already names its tool, document and place.
        Models add the document again (read cursor="c3" document="d1"), or give
        an open cursor to read. Both are continued with the cursor alone, by the
        tool that made it. A cursor with another anchor (a page, a pattern) is
        left to the argument check, which refuses it."""
        cursor = (arguments or {}).get('cursor')
        if not isinstance(cursor, str) or cursor not in self.cursors or set(arguments) - {'cursor', 'document'}:
            return name, arguments
        return self.cursors[cursor][0], {'cursor': cursor}

    def translate(self, name: str, arguments: dict) -> dict:
        """Model arguments with handles -> ResearchTools arguments. Raises HandleError."""
        schema = VIEW_SCHEMAS.get(name)
        if schema is None:
            raise HandleError(f'unknown tool {name!r}')
        try:
            args = schema.model_validate(arguments or {})
        except ValidationError as exc:
            problems = '; '.join(f'{".".join(map(str, e["loc"])) or "arguments"}: {e["msg"]}'
                                 for e in exc.errors(include_url=False))
            raise HandleError(problems) from None
        if getattr(args, 'cursor', None):
            if args.cursor not in self.cursors or self.cursors[args.cursor][0] != name:
                raise HandleError(f'unknown {name} cursor {args.cursor!r}')
            return dict(self.cursors[args.cursor][1])
        if name == 'search':
            raw = {'query': args.query}
            if args.document:
                raw['document_id'] = self._doc(args.document)
            if args.kind:
                raw['kind'] = args.kind
            return raw
        if name == 'open':
            if args.page:
                document_id, page_id = self._page(args.page)
                if args.document and self._doc(args.document) != document_id:
                    raise HandleError(f'page {args.page!r} is not in {args.document!r}')
                return {'document_id': document_id, 'page_id': page_id}
            return {'document_id': self._doc(args.document)}
        if name == 'read':
            page = args.page
            if not page:
                try:
                    document_id, block_id = self._block(args.block)
                except HandleError:
                    # A block not shown in this run on a page that exists
                    # (block="d8.p42.b20", made up from the page): read the page.
                    _, page, _ = self._location(args.block)
                    if page not in self.pages or args.start is not None or args.end is not None:
                        raise
            if page:
                document_id, page_id = self.pages[page] if not args.page else self._page(page)
            if args.document and self._doc(args.document) != document_id:
                raise HandleError(f'{args.page or args.block!r} is not in {args.document!r}')
            if page:
                return {'document_id': document_id, 'page_id': page_id}
            raw = {'document_id': document_id, 'block_id': block_id}
            if args.start is not None:
                raw['start'] = args.start
            if args.end is not None:
                raw['end'] = args.end
            return raw
        if name == 'grep':
            # Without a document: every document of the run (CourseTools.execute).
            where = ({'document_id': self._doc(args.document)} if args.document
                     else {'documents': list(self.documents.values())})
            return {**where, 'pattern': args.pattern, 'case_sensitive': args.case_sensitive}
        if name == 'show_page':
            document_id, page_id = self._page(args.page)
            page_no = self.page_numbers.get((document_id, page_id))
            if not page_no:
                raise HandleError(f'page {args.page!r} has no preview image')
            raw = {'document_id': document_id, 'page_id': page_id, 'page_no': page_no}
            if args.caption and args.caption.strip():
                raw['caption'] = ' '.join(args.caption.split())[:160]
            return raw
        if args.image not in self.images:
            raise HandleError(f'unknown image {args.image!r}; use an image handle from an earlier result')
        asset_id, page_id = self.images[args.image]
        raw = {'asset_id': asset_id, 'question': args.question}
        if page_id:
            raw['page_id'] = page_id
        return raw

    # -- rendering -----------------------------------------------------------

    def _page_header(self, document_id, page_ref) -> str:
        handle = self.page(page_ref['page_id'], document_id)
        previous, following, position, count = self.neighbours.get(handle, (None, None, 0, 0))
        parts = [handle, self.filenames.get(str(document_id), 'unknown document')]
        # A page missing from the index has no known place: say nothing of it,
        # rather than "first page" and "last page".
        if handle in self.neighbours:
            if count:
                parts.append(f'page {position} of {count}')
            parts.append(f'previous {previous}' if previous else 'first page')
            parts.append(f'next {following}' if following else 'last page')
        if page_ref.get('preview_asset_id'):
            parts.append('page image ' + self.image(page_ref['preview_asset_id'], page_ref['page_id']))
        return ' · '.join(parts)

    def _legend(self, document_ids) -> str:
        seen = []
        for document_id in document_ids:
            if document_id not in seen:
                seen.append(document_id)
        return 'documents: ' + ', '.join(
            f'{self.doc_handles.get(d, "d?")} = {self.filenames.get(d, "unknown")}' for d in seen)

    @staticmethod
    def _issue_codes(issues) -> str:
        return ', '.join(str(i.get('code') or i.get('type') or i) if isinstance(i, dict) else str(i)
                         for i in issues or [])

    def _block_line(self, document_id, item, evidence_id, page_image=None) -> str:
        handle = self.block(document_id, item['block_id'], (item.get('page') or {}).get('page_id'))
        label = f'[{evidence_id}] ' if evidence_id else '[no evidence] '
        line = f'{label}{handle} {item.get("type") or "block"}'
        images = [self.image(a['asset_id']) for a in item.get('assets') or [] if a.get('asset_id')]
        if images:
            line += ' (image ' + ', '.join(images) + ')'
        start, end, length = (item.get('range') or {}).get('start'), (item.get('range') or {}).get('end'), \
            item.get('block_length')
        if item.get('returned_complete_block') is False and length is not None:
            line += f' (characters {start}-{end} of {length})'
        content = item.get('content') or ''
        line += ': ' + (content if content.strip() else '(no text)')
        if item.get('content_description'):
            line += f'\n    description by {item.get("description_origin") or "unknown"}'
            if item.get('description_checked') is False:
                line += ' (unchecked; view the image before relying on it)'
            line += f': {item["content_description"]}'
        if item.get('source_completeness') not in (None, 'complete'):
            line += (f'\n    source {item["source_completeness"]}: the text may miss content; '
                     f'check the page image{" " + page_image if page_image else ""} with view_image')
        if item.get('issues'):
            line += '\n    issues: ' + self._issue_codes(item['issues'])
        return line

    def render(self, name: str, raw_args: dict, result: dict) -> str:
        if not result.get('ok'):
            return error_text(result)
        render = getattr(self, '_render_' + name)
        lines = render(raw_args, result)
        notes = [str(i) for i in result.get('issues') or [] if isinstance(i, str)]
        if notes:
            lines.append('notes: ' + ', '.join(dict.fromkeys(notes)))
        return '\n'.join(lines)

    def _render_search(self, raw_args, result):
        items = result.get('items') or []
        if not items:
            return ['no matching course location' + (' (all results filtered)' if result.get('all_filtered') else '')
                    + '; reformulate or inspect nearby pages']
        lines = [f'{len(items)} locations (leads, not evidence; read a page or block before citing)',
                 self._legend([i['document_id'] for i in items])]
        for item in items:
            text = ' … '.join(_snippet_text(s) for s in item.get('snippets') or [])
            line = (f'{self.block(item["document_id"], item["block_id"], item["page_id"])} '
                    f'{item.get("type") or "block"}: {text}')
            if item.get('source_completeness') not in (None, 'complete'):
                line += f' [source {item["source_completeness"]}]'
            lines.append(line)
        if result.get('truncated'):
            lines.append('more results exist; reformulate to see others')
        return lines

    def _evidence_for(self, result, index):
        ids = result.get('item_evidence_ids')
        return ids[index] if ids and index < len(ids) else None

    def _render_read(self, raw_args, result):
        document_id = raw_args['document_id']
        items = result.get('items') or []
        page_ref = result.get('page') or (items[0].get('page') if items else None)
        lines = [self._page_header(document_id, page_ref)] if page_ref else []
        shown = set()
        for number, item in enumerate(items):
            if _page_furniture(item):
                continue
            if page_ref and item.get('page') and item['page'].get('page_id') != page_ref.get('page_id'):
                lines.append(self._page_header(document_id, item['page']))
                page_ref = item['page']
            preview = page_ref and page_ref.get('preview_asset_id')
            lines.append(self._block_line(document_id, item, self._evidence_for(result, number),
                                          self.image(preview, page_ref['page_id']) if preview else None))
            shown.add(item.get('block_id'))
        # Incomplete blocks already shown carry their own note; list only the others.
        for missing in result.get('unavailable') or []:
            if missing.get('scope') == 'block':
                if missing.get('block_id') in shown or missing.get('type') == 'navigation':
                    continue
                lines.append(f'not returned: {self.block(document_id, missing["block_id"])} {missing.get("type")} '
                             f'(source {missing.get("code")}); check the page image with view_image')
            else:
                lines.append(f'page issue: {missing.get("code")} {missing.get("message") or ""}'.rstrip())
        cursor = self._cursor('read', raw_args, result.get('next_cursor'))
        if cursor:
            lines.append(f'incomplete: continue with read(cursor="{cursor}")')
        return lines

    def _render_open(self, raw_args, result):
        document_id = result.get('document_id') or raw_args['document_id']
        items = result.get('items') or []
        lines = [f'pages of {self.doc_handles.get(str(document_id), "d?")} '
                 f'({self.filenames.get(str(document_id), "unknown")}, {result.get("page_count")} pages)']
        for item in items:
            line = self.page(item['page_id'], document_id)
            if item.get('title'):
                line += f' "{item["title"]}"'
            lines.append(f'{line}: {item.get("summary") or "(no text)"}')
        cursor = self._cursor('open', raw_args, result.get('next_cursor'))
        if cursor:
            lines.append(f'more pages: open(cursor="{cursor}")')
        return lines

    def _render_grep(self, raw_args, result):
        items = result.get('items') or []
        lines = [f'{len(items)} matches (leads; read them before citing)']
        if 'documents' in raw_args and items:
            lines.append(self._legend([i['document_id'] for i in items]))
        for item in items:
            document_id = item.get('document_id') or raw_args['document_id']
            lines.append(f'{self.block(document_id, item["block_id"], item["page"]["page_id"])} '
                         f'{item.get("type") or "block"}: …{item.get("context") or ""}…')
        cursor = self._cursor('grep', raw_args, result.get('next_cursor'))
        if cursor:
            lines.append(f'more matches: grep(cursor="{cursor}")')
        if result.get('more_in'):
            lines.append('more matches in ' + ', '.join(self.doc_handles.get(d, 'd?') for d in result['more_in'])
                         + '; grep one of them with its document handle')
        if result.get('failed_in'):
            lines.append('could not search ' + ', '.join(self.doc_handles.get(d, 'd?') for d in result['failed_in'])
                         + '; grep it alone with its document handle to see why')
        return lines

    def _render_view_image(self, raw_args, result):
        lines = []
        for number, item in enumerate(result.get('items') or []):
            evidence_id = self._evidence_for(result, number)
            label = f'[{evidence_id}] ' if evidence_id else '[no evidence] '
            where = self.page(item['page_id'], item.get('document_id'))
            lines.append(f'{label}visual observation of {self.image(item["asset_id"], raw_args.get("page_id"))} '
                         f'on {where} (written by a vision model, not PDF text): {item.get("content") or ""}')
            if item.get('uncertainties'):
                lines.append('    uncertain: ' + '; '.join(map(str, item['uncertainties'])))
        return lines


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
        if name == 'view_image' and self.visual_calls >= self.max_visual_calls:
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
            result = await self.execute(name, raw)
            row = self.trace[-1]
            row['model_arguments'] = arguments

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
        tick = time.monotonic()
        row = {'event': 'tool', 'name': name, 'arguments': arguments, 'dispatched': False}
        self.trace.append(row)
        try:
            result = self._limit_error(name, tick)
            if result is None:
                row['dispatched'] = True
                if name == 'view_image':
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
            return result
        except (ResearchQuotaExceeded, ResearchRunStopped):
            # The student's quota or the run ended: stop the run, not just this tool.
            row['ok'], row['error'] = False, 'run_stopped'
            raise
        except Exception as exc:
            row['ok'], row['error'] = False, type(exc).__name__
            failure_log.record('tool_' + name, type(exc).__name__)
            result = {'ok': False, 'error': {'code': 'tool_failed', 'type': type(exc).__name__}}
            row['result'] = result
            return result
        finally:
            row['elapsed_seconds'] = time.monotonic() - tick
