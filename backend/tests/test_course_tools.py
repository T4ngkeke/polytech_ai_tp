"""Course tools: handles, compact text, budget and evidence, without a database."""
from uuid import uuid4

import pytest

from backend.app.agent.tools.course import CourseTools
from backend.app.agent.evidence import EvidenceStore
from backend.app.agent.result import ResearchQuotaExceeded, ResearchRunStopped
from backend.app.agent.tools.access import ResearchScope
from backend.app.services.document_access import DocumentNotFound


class ReaderFixture:
    def __init__(self):
        self.doc, self.rev, self.page, self.block = (uuid4() for _ in range(4))
        self.scope = ResearchScope(*(uuid4() for _ in range(5)), {self.doc: self.rev})
        self.executions = self.access_checks = 0
        self.revoked = False

    async def _revision(self, document_id):
        self.access_checks += 1
        if self.revoked or document_id != self.doc:
            raise DocumentNotFound('not_found')

    async def execute(self, name, arguments):
        self.executions += 1
        await self._revision(self.doc)
        continued = bool(arguments.get('cursor'))
        return {'ok': True, 'truncated': not continued,
                'next_cursor': None if continued else 'opaque-next-range',
                'items': [{'block_id': str(self.block), 'type': 'text',
                    'page': {'page_id': str(self.page), 'preview_page_no': 9},
                    'range': {'start': 15 if continued else 10, 'end': 20 if continued else 15},
                    'block_length': 30, 'content': 'world' if continued else 'hello',
                    'source': {'content_origin': 'pdf_native'},
                    'source_completeness': 'partial', 'issues': ['partial_source']} ]}

    def request(self, **extra):
        return {'document_id': str(self.doc), 'page_id': str(self.page), **extra}


@pytest.mark.asyncio
async def test_search_results_do_not_become_verified_evidence():
    tools = ReaderFixture()
    course = CourseTools(tools)
    result = await course.execute('search', {'query': 'restriction'})
    assert result['ok'] and not len(course.evidence)
    assert 'evidence_ids' not in result


@pytest.mark.asyncio
async def test_partial_read_and_its_continuation_are_separate_evidence():
    tools = ReaderFixture()
    course = CourseTools(tools)
    first = await course.execute('read', tools.request())
    assert first['evidence_ids'] == ['E1'] and first['next_cursor'] == 'opaque-next-range'
    assert not course.evidence.get('E1').returned_complete_block
    continued = await course.execute('read', tools.request(cursor=first['next_cursor']))
    assert continued['evidence_ids'] == ['E2'] and tools.executions == 2


@pytest.mark.asyncio
async def test_revoked_access_returns_no_content_and_no_evidence():
    tools = ReaderFixture()
    course = CourseTools(tools)
    assert (await course.execute('read', tools.request()))['ok']
    tools.revoked = True
    result = await course.execute('read', tools.request())
    assert not result['ok'] and 'items' not in result
    assert len(course.evidence) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize('stop', [ResearchQuotaExceeded, ResearchRunStopped])
async def test_quota_or_cancel_stops_the_run_instead_of_failing_one_tool(stop):
    class Stopping(ReaderFixture):
        async def execute(self, name, arguments):
            raise stop('stopped')
    tools = Stopping()
    course = CourseTools(tools)
    with pytest.raises(stop):
        await course.execute('read', tools.request())
    assert course.trace[-1]['error'] == 'run_stopped'


def test_only_read_ranges_become_evidence_and_repeats_reuse_their_id():
    doc, rev, page, block = (uuid4() for _ in range(4))
    store = EvidenceStore({doc: rev})

    def read(start, end):
        return {'ok': True, 'items': [{
            'block_id': str(block), 'type': 'text', 'block_length': 30,
            'page': {'page_id': str(page), 'preview_page_no': 3},
            'range': {'start': start, 'end': end}, 'content': 'x' * (end - start)}]}
    search = {'ok': True, 'items': [{'block_id': str(block), 'snippets': [{'content': 'x'}]}]}
    assert store.add_read(doc, search) == []
    assert store.add_read(doc, read(0, 8)) == ['E1']
    assert store.add_read(doc, read(20, 30)) == ['E2']
    assert store.add_read(doc, read(0, 8)) == []
    assert store.add_read(uuid4(), read(0, 8)) == []  # outside the run's snapshot
    assert len(store) == 2 and not store.get('E1').returned_complete_block


class ViewFixture:
    """Two PDF pages (9, 10) of one document, with realistic reader envelopes."""
    def __init__(self):
        self.doc, self.rev, self.p9, self.p10, self.preview = (uuid4() for _ in range(5))
        self.heading, self.text, self.footer, self.figure = (uuid4() for _ in range(4))
        self.scope = ResearchScope(*(uuid4() for _ in range(5)), {self.doc: self.rev})
        self.calls = []

    async def page_index(self):
        return {str(self.doc): {'filename': 'Algebre.pdf', 'pages': [
            {'page_id': str(self.p9), 'pdf_page_no': 9}, {'page_id': str(self.p10), 'pdf_page_no': 10}]}}

    async def check_access(self, document_ids=()):
        if any(document_id != self.doc for document_id in document_ids):
            raise DocumentNotFound('not_found')

    def _ref(self, page_id, number):
        return {'page_id': str(page_id), 'order_index': number - 1, 'source_slide_no': number,
                'preview_page_no': number, 'preview_asset_id': str(self.preview)}

    def _block(self, block_id, page_id, number, kind, content, start=0, length=None):
        length = len(content) if length is None else length
        return {'block_id': str(block_id), 'page': self._ref(page_id, number), 'type': kind,
                'content': content, 'range': {'start': start, 'end': start + len(content)},
                'block_length': length, 'returned_complete_block': start == 0 and len(content) == length,
                'source': {'content_origin': 'pdf_text_layer', 'extraction_method': 'mineru_hybrid'},
                'source_completeness': 'complete', 'issues': [], 'index_state': 'searchable',
                'edited_by_teacher': False, 'assets': []}

    async def execute(self, name, arguments):
        self.calls.append((name, arguments))
        if name == 'search':
            return {'ok': True, 'issues': [], 'items': [{
                'document_id': str(self.doc), 'revision_id': str(self.rev), 'page_id': str(self.p9),
                'pdf_page_no': 9, 'block_id': str(self.text), 'type': 'text',
                'source_completeness': 'complete', 'issues': [],
                'snippets': [{'chunk_id': str(uuid4()), 'range': {'start': 0, 'end': 17},
                              'content': 'Produit cartésien'}]}]}
        if name == 'read' and arguments.get('page_id') == str(self.p9) and not arguments.get('cursor'):
            figure = self._block(self.figure, self.p9, 9, 'figure', 'Schéma')
            figure['assets'] = [{'asset_id': str(uuid4()), 'kind': 'figure'}]
            return {'ok': True, 'issues': [], 'truncated': True, 'next_cursor': 'signed-page-cursor',
                    'page': self._ref(self.p9, 9), 'unavailable': [], 'items': [
                        self._block(self.heading, self.p9, 9, 'heading', 'Exemple'),
                        self._block(self.footer, self.p9, 9, 'navigation', '9'),
                        self._block(self.text, self.p9, 9, 'text', 'Produit cartésien', length=40),
                        figure]}
        if name == 'read' and arguments.get('cursor'):
            return {'ok': True, 'issues': [], 'truncated': False, 'next_cursor': None,
                    'page': self._ref(self.p9, 9), 'unavailable': [], 'items': [
                        self._block(self.text, self.p9, 9, 'text', ' : combinaisons', start=17, length=40)]}
        if name == 'read' and arguments.get('block_id') == str(self.text):
            return {'ok': True, 'issues': [], 'truncated': False, 'next_cursor': None, 'items': [
                self._block(self.text, self.p9, 9, 'text', 'Produit cartésien', length=40)]}
        if name == 'read' and arguments.get('page_id') == str(self.p10):
            return {'ok': True, 'issues': [], 'truncated': False, 'next_cursor': None,
                    'page': self._ref(self.p10, 10), 'unavailable': [], 'items': [
                        self._block(uuid4(), self.p10, 10, 'text', 'Vin3 = product(Vin1, Années)')]}
        if name == 'open':
            return {'ok': True, 'issues': [], 'document_id': str(self.doc), 'page_count': 2,
                    'next_cursor': None if arguments.get('cursor') else 'signed-open-cursor',
                    'items': [{**self._ref(self.p9, 9), 'title': None, 'summary': 'Exemple'}]}
        if name == 'view_image':
            return {'ok': True, 'issues': [], 'items': [{
                'document_id': str(self.doc), 'revision_id': str(self.rev), 'page_id': arguments['page_id'],
                'pdf_page_no': 9, 'block_id': None, 'asset_id': arguments['asset_id'],
                'origin': 'live_visual', 'content': 'Deux tables', 'uncertainties': ['couleurs']}]}
        raise AssertionError((name, arguments))


@pytest.mark.asyncio
async def test_view_uses_handles_and_hides_reader_metadata():
    tools = ViewFixture()
    course = CourseTools(tools)
    text, ok = await course.call('search', {'query': 'produit cartésien'})
    assert ok and 'd1.p9.b1 text: Produit cartésien' in text and 'd1 = Algebre.pdf' in text
    assert str(tools.text) not in text and not len(course.evidence)
    text, ok = await course.call('read', {'page': 'd1.p9'})
    assert tools.calls[-1] == ('read', {'document_id': str(tools.doc), 'page_id': str(tools.p9)})
    lines = text.splitlines()
    assert lines[0] == 'd1.p9 · Algebre.pdf · page 1 of 2 · first page · next d1.p10 · page image a1'
    # Each line carries its own evidence ID; the footer block is not shown.
    assert lines[1] == '[E1] d1.p9.b2 heading: Exemple'
    assert lines[2] == '[E3] d1.p9.b1 text (characters 0-17 of 40): Produit cartésien'
    assert lines[3] == '[E4] d1.p9.b3 figure (image a2): Schéma'
    assert 'mineru' not in text and 'index_state' not in text and str(tools.p9) not in text
    assert lines[-1] == 'incomplete: continue with read(cursor="c1")'
    assert course.trace[-1]['result']['item_evidence_ids'] == ['E1', 'E2', 'E3', 'E4']


@pytest.mark.asyncio
async def test_a_page_missing_from_the_index_is_not_called_first_and_last():
    class OnlyNine(ViewFixture):
        async def page_index(self):
            index = await super().page_index()
            index[str(self.doc)]['pages'] = index[str(self.doc)]['pages'][:1]
            return index
    tools = OnlyNine()
    course = CourseTools(tools)
    await course.call('read', {'page': 'd1.p9'})
    header = course.view._page_header(tools.doc, tools._ref(tools.p10, 10))
    assert 'Algebre.pdf' in header and 'first page' not in header and 'last page' not in header


@pytest.mark.asyncio
async def test_next_page_and_cursor_handles_resolve_without_navigate():
    tools = ViewFixture()
    course = CourseTools(tools)
    await course.call('read', {'page': 'd1.p9'})
    text, ok = await course.call('read', {'page': 'd1.p10'})
    assert ok and text.splitlines()[0].startswith('d1.p10 · Algebre.pdf · page 2 of 2 · previous d1.p9 · last page')
    text, ok = await course.call('read', {'cursor': 'c1'})
    assert tools.calls[-1] == ('read', {'document_id': str(tools.doc), 'page_id': str(tools.p9),
                                        'cursor': 'signed-page-cursor'})
    assert '[E6] d1.p9.b2 text (characters 17-32 of 40):  : combinaisons' in text
    await course.call('open', {'page': 'd1.p9'})
    await course.call('open', {'cursor': 'c2'})
    # An open cursor carries its own position and may not repeat the anchor.
    assert tools.calls[-1] == ('open', {'document_id': str(tools.doc), 'cursor': 'signed-open-cursor'})


@pytest.mark.asyncio
async def test_a_cursor_with_its_document_or_given_to_another_tool_still_continues():
    tools = ViewFixture()
    course = CourseTools(tools)
    await course.call('read', {'page': 'd1.p9'})                    # makes c1, a read cursor
    text, ok = await course.call('read', {'cursor': 'c1', 'document': 'd1'})
    assert ok and tools.calls[-1] == ('read', {'document_id': str(tools.doc), 'page_id': str(tools.p9),
                                               'cursor': 'signed-page-cursor'})
    await course.call('open', {'page': 'd1.p9'})                    # makes c2, an open cursor
    text, ok = await course.call('read', {'cursor': 'c2'})
    assert ok and tools.calls[-1] == ('open', {'document_id': str(tools.doc), 'cursor': 'signed-open-cursor'})
    assert course.trace[-1]['name'] == 'open'
    # A cursor with another anchor is still refused, and so is an unknown cursor.
    text, ok = await course.call('read', {'cursor': 'c1', 'page': 'd1.p10'})
    assert not ok and 'exactly one of page, pages, block or cursor' in text
    text, ok = await course.call('read', {'cursor': 'c9'})
    assert not ok and "unknown read cursor 'c9'" in text


@pytest.mark.asyncio
async def test_failed_visual_calls_do_not_use_the_visual_budget():
    tools = ViewFixture()
    real = tools.execute
    failures = [True, True]
    async def execute(name, arguments):
        if name == 'view_image' and failures:
            failures.pop()
            return {'ok': False, 'error': {'code': 'vision_timeout', 'message': 'ask a narrower question'}}
        return await real(name, arguments)
    tools.execute = execute
    course = CourseTools(tools, max_visual_calls=1)
    await course.call('read', {'page': 'd1.p9'})
    for _ in range(2):
        text, ok = await course.call('view_image', {'image': 'a1', 'question': 'Tout ?'})
        assert not ok and text == 'error: vision_timeout (ask a narrower question)'
    text, ok = await course.call('view_image', {'image': 'a1', 'question': 'Quelles tables ?'})
    assert ok and course.visual_calls == 1
    # Failed calls still take tool slots.
    assert len(course.trace) == 4


@pytest.mark.asyncio
async def test_a_visual_call_ends_with_the_research_time():
    import asyncio
    import time
    tools = ViewFixture()
    real = tools.execute
    async def execute(name, arguments):
        if name == 'view_image':
            await asyncio.sleep(30)
        return await real(name, arguments)
    tools.execute = execute
    course = CourseTools(tools, research_seconds=0.3)
    await course.call('read', {'page': 'd1.p9'})
    tick = time.monotonic()
    text, ok = await course.call('view_image', {'image': 'a1', 'question': 'Tout ?'})
    # The rest of the run is left for the answer.
    assert not ok and text.startswith('error: vision_timeout') and 'research time is over' in text
    assert time.monotonic() - tick < 1 and course.visual_calls == 0


@pytest.mark.asyncio
async def test_page_image_handle_supplies_page_for_view_image():
    tools = ViewFixture()
    course = CourseTools(tools)
    await course.call('read', {'page': 'd1.p9'})
    text, ok = await course.call('view_image', {'image': 'a1', 'question': 'Quelles tables ?'})
    assert tools.calls[-1] == ('view_image', {'asset_id': str(tools.preview), 'question': 'Quelles tables ?',
                                              'page_id': str(tools.p9)})
    assert ok and text.startswith('[E5] visual observation of a1 on d1.p9 (written by a vision model')
    assert 'uncertain: couleurs' in text


@pytest.mark.asyncio
async def test_unknown_handle_is_refused_before_dispatch_and_takes_a_slot():
    tools = ViewFixture()
    course = CourseTools(tools)
    text, ok = await course.call('read', {'page': 'd1.p99'})
    assert not ok and text.startswith("error: invalid_arguments (unknown page 'd1.p99'")
    text, ok = await course.call('read', {'block': 'b1', 'page': 'd1.p9'})
    assert not ok and 'give exactly one of page, pages, block or cursor' in text
    text, ok = await course.call('read', {'document_id': str(tools.doc), 'page_id': str(tools.p9)})
    assert not ok and 'invalid_arguments' in text
    assert tools.calls == [] and len(course.trace) == 3
    for _ in range(5):
        await course.call('search', {'query': 'x'})
    text, ok = await course.call('read', {'block': 'b1'})
    assert not ok and text.startswith('error: research_budget_exhausted')


def test_model_visible_schemas_name_no_backend_identifiers():
    from backend.app.agent.tools.course import VIEW_SCHEMAS
    for schema in VIEW_SCHEMAS.values():
        names = set(schema.model_json_schema()['properties'])
        assert not names & {'document_id', 'page_id', 'block_id', 'asset_id', 'top_k', 'budget'}


def test_only_short_navigation_blocks_are_hidden():
    from backend.app.agent.tools.course import ToolView
    doc, page = str(uuid4()), str(uuid4())
    view = ToolView({doc: {'filename': 'SQL.pdf', 'pages': [{'page_id': page, 'pdf_page_no': 21}]}})
    ref = {'page_id': page, 'preview_page_no': 21, 'preview_asset_id': None}
    note = 'Interdit, car cru et region ne sont pas au même niveau de regroupement que max(degre)'
    items = [{'block_id': str(uuid4()), 'page': ref, 'type': 'navigation', 'content': text,
              'range': {'start': 0, 'end': len(text)}, 'block_length': len(text)}
             for text in ('21', 'D!', note)]
    text = view.render('read', {'document_id': doc, 'page_id': page},
                       {'ok': True, 'page': ref, 'items': items, 'item_evidence_ids': ['E1', 'E2', 'E3']})
    assert text.splitlines()[1:] == [f'[E3] d1.p21.b1 navigation: {note}']


@pytest.mark.asyncio
async def test_copied_location_resolves_only_to_the_block_shown_there():
    tools = ViewFixture()
    course = CourseTools(tools, max_tool_calls=20)
    await course.call('search', {'query': 'produit cartésien'})  # shows "d1.p9.b1 text: ..."
    for copied in ('d1.p9.b1', 'd1.p9 b1', 'd1.b1', 'b1'):
        text, ok = await course.call('read', {'block': copied})
        assert ok and tools.calls[-1] == ('read', {'document_id': str(tools.doc), 'block_id': str(tools.text)})
    text, ok = await course.call('read', {'page': 'd1.p9 b1'})
    assert ok and tools.calls[-1] == ('read', {'document_id': str(tools.doc), 'page_id': str(tools.p9)})
    # A block not shown on the page it names is never another block: the
    # page is read when it exists, else the call is refused.
    for unknown in ('d1.p10.b1', 'd1.p10.b7'):
        text, ok = await course.call('read', {'block': unknown})
        assert ok and tools.calls[-1] == ('read', {'document_id': str(tools.doc), 'page_id': str(tools.p10)})
    calls = len(tools.calls)
    for bad in ({'block': 'd2.b1'}, {'block': 'b1 extra'}, {'page': 'd1.p10 b1'}, {'block': 'd1.p99.b7'},
                {'block': 'd1.p10.b7', 'start': 0, 'end': 5}):
        text, ok = await course.call('read', bad)
        assert not ok and text.startswith('error: invalid_arguments')
    assert len(tools.calls) == calls


@pytest.mark.asyncio
async def test_read_accepts_the_document_of_its_page_or_block():
    tools = ViewFixture()
    course = CourseTools(tools, max_tool_calls=20)
    await course.call('search', {'query': 'produit cartésien'})  # shows d1.p9.b1
    text, ok = await course.call('read', {'document': 'd1', 'page': 'd1.p10'})
    assert ok and tools.calls[-1] == ('read', {'document_id': str(tools.doc), 'page_id': str(tools.p10)})
    text, ok = await course.call('read', {'document': 'd1', 'block': 'd1.p9.b1'})
    assert ok and tools.calls[-1] == ('read', {'document_id': str(tools.doc), 'block_id': str(tools.text)})
    # The block's page given as well names the same target.
    text, ok = await course.call('read', {'document': 'd1', 'page': 'd1.p9', 'block': 'd1.p9.b1'})
    assert ok and tools.calls[-1] == ('read', {'document_id': str(tools.doc), 'block_id': str(tools.text)})
    calls = len(tools.calls)
    for bad in ({'document': 'd2', 'page': 'd1.p10'}, {'document': 'd1', 'cursor': 'c1'},
                {'page': 'd1.p10', 'block': 'd1.p9.b1'}):
        text, ok = await course.call('read', bad)
        assert not ok and text.startswith('error: invalid_arguments')
    assert len(tools.calls) == calls


class GrepFixture(ViewFixture):
    """Three documents; grep finds a match in the first two, many in the second."""
    def __init__(self, matches=(1, 25, 0)):
        super().__init__()
        self.docs = [self.doc, uuid4(), uuid4()]
        self.matches = dict(zip(map(str, self.docs), matches))
        self.pages = {str(d): uuid4() for d in self.docs}

    async def page_index(self):
        return {str(d): {'filename': f'Cours{n}.pdf', 'pages': [
            {'page_id': str(self.pages[str(d)]), 'pdf_page_no': 4}]} for n, d in enumerate(self.docs, 1)}

    async def execute(self, name, arguments):
        self.calls.append((name, arguments))
        assert name == 'grep' and 'documents' not in arguments
        count = self.matches[arguments['document_id']]
        page = self.pages[arguments['document_id']]
        items = [{'block_id': str(uuid4()), 'type': 'text', 'page': self._ref(page, 4),
                  'range': {'start': 0, 'end': 5}, 'context': f'fuite {n}'} for n in range(min(count, 20))]
        return {'ok': True, 'issues': [], 'items': items,
                'next_cursor': 'signed-grep-cursor' if count > 20 else None}


@pytest.mark.asyncio
async def test_grep_without_a_document_searches_every_document_as_one_call():
    tools = GrepFixture()
    course = CourseTools(tools)
    text, ok = await course.call('grep', {'pattern': 'fuite'})
    assert ok and [a['document_id'] for _, a in tools.calls] == [str(d) for d in tools.docs]
    lines = text.splitlines()
    # The first 20 matches in document order; one tool slot.
    assert lines[0] == '20 matches (leads; read them before citing)'
    assert lines[1] == 'documents: d1 = Cours1.pdf, d2 = Cours2.pdf'
    assert lines[2].startswith('d1.p4.b1 text: …fuite 0…') and lines[3].startswith('d2.p4.b2 text: …fuite 0…')
    assert lines[-1] == 'more matches in d2; grep one of them with its document handle'
    assert 'cursor' not in text and len(course.trace) == 1


@pytest.mark.asyncio
async def test_grep_over_every_document_says_which_one_could_not_be_searched():
    class OneFails(GrepFixture):
        async def execute(self, name, arguments):
            if arguments['document_id'] == str(self.docs[0]):
                self.calls.append((name, arguments))
                return {'ok': False, 'error': {'code': 'source_unavailable'}}
            return await super().execute(name, arguments)
    # d1 fails, d3 has no match: "0 matches" and d1 named, not d1's error.
    tools = OneFails(matches=(1, 0, 0))
    text, ok = await CourseTools(tools).call('grep', {'pattern': 'fuite'})
    assert ok and text.splitlines()[0] == '0 matches (leads; read them before citing)'
    assert text.splitlines()[-1] == 'could not search d1; grep it alone with its document handle to see why'
    # d1 fails, d2 has matches: the matches, and d1 still named.
    tools = OneFails(matches=(1, 2, 0))
    text, ok = await CourseTools(tools).call('grep', {'pattern': 'fuite'})
    assert ok and text.splitlines()[0] == '2 matches (leads; read them before citing)'
    assert 'could not search d1' in text
    # Every document fails: the call fails with the error.
    class AllFail(GrepFixture):
        async def execute(self, name, arguments):
            return {'ok': False, 'error': {'code': 'source_unavailable'}}
    text, ok = await CourseTools(AllFail()).call('grep', {'pattern': 'fuite'})
    assert not ok and 'source_unavailable' in text


@pytest.mark.asyncio
async def test_grep_in_one_document_keeps_its_cursor():
    tools = GrepFixture()
    course = CourseTools(tools)
    text, ok = await course.call('grep', {'document': 'd2', 'pattern': 'fuite'})
    assert ok and tools.calls == [('grep', {'document_id': str(tools.docs[1]), 'pattern': 'fuite',
                                            'case_sensitive': False})]
    assert text.splitlines()[-1] == 'more matches: grep(cursor="c1")'
    text, ok = await course.call('grep', {'document': 'd1'})
    assert not ok and 'give a pattern' in text



def test_an_unchecked_picture_description_says_so_in_search_and_read():
    from backend.app.agent.tools.course import ToolView
    doc, page, block = str(uuid4()), str(uuid4()), str(uuid4())
    view = ToolView({doc: {'filename': 'Heritage.pdf', 'pages': [{'page_id': page, 'pdf_page_no': 10}]}})
    search = {'ok': True, 'items': [{
        'document_id': doc, 'page_id': page, 'block_id': block, 'type': 'figure', 'snippets': [
            {'content': 'graph TD A --> B', 'description_by': 'model', 'description_checked': False}]}]}
    assert '(unchecked picture description by model) graph TD A --> B' in view.render(
        'search', {'query': 'héritage'}, search)
    ref = {'page_id': page, 'preview_page_no': 10, 'preview_asset_id': None}
    item = {'block_id': block, 'page': ref, 'type': 'figure', 'content': '',
            'content_description': 'graph TD A --> B', 'description_origin': 'model',
            'description_checked': False}
    read = {'ok': True, 'page': ref, 'items': [item], 'item_evidence_ids': ['E1']}
    assert ('description by model (unchecked; view the image before relying on it): graph TD A --> B'
            in view.render('read', {'document_id': doc, 'page_id': page}, read))
    item.update(description_origin='teacher', description_checked=True)
    assert 'description by teacher: graph TD A --> B' in view.render(
        'read', {'document_id': doc, 'page_id': page}, read)


@pytest.mark.asyncio
async def test_read_pages_reads_each_page_and_each_takes_a_slot():
    tools = ViewFixture()
    course = CourseTools(tools, max_tool_calls=20)
    text, ok = await course.call('read', {'pages': ['d1.p9', 'd1.p10', 'd1.p9']})
    assert ok and [c[1].get('page_id') for c in tools.calls] == [str(tools.p9), str(tools.p10)]
    assert len(course.trace) == 2 and text.startswith('d1.p9 · ') and '\n\nd1.p10 · ' in text
    # More than five, or pages with another target, is refused before dispatch.
    for bad in ({'pages': [f'd1.p{n}' for n in range(1, 7)]}, {'pages': ['d1.p9'], 'page': 'd1.p10'}):
        text, ok = await course.call('read', bad)
        assert not ok and text.startswith('error: invalid_arguments')
    assert len(tools.calls) == 2


@pytest.mark.asyncio
async def test_repeated_full_page_or_block_read_returns_pointer_without_re_executing():
    tools = ViewFixture()
    course = CourseTools(tools, max_tool_calls=20)
    # p10 is returned in full (not truncated); reading it again returns a short pointer.
    text, ok = await course.call('read', {'page': 'd1.p10'})
    assert ok and len(tools.calls) == 1
    again, ok = await course.call('read', {'page': 'd1.p10'})
    assert ok and len(tools.calls) == 1
    assert again.startswith('already read d1.p10 in full above ([E1]); do not re-read.')
    assert 'view_image on a1' in again
    assert course.trace[-1].get('cached') is True

    # p9 is truncated, so p9 itself is NOT cached, but its complete figure block IS cached.
    # Handles so far: b1 (p10 text), b2 (p9 heading), b3 (p9 incomplete text), b4 (p9 figure).
    await course.call('read', {'page': 'd1.p9'})
    calls_after_p9 = len(tools.calls)
    # Complete figure block b4 on p9 -> cached pointer naming its figure image handle.
    fig_again, ok = await course.call('read', {'block': 'd1.p9.b4'})
    assert ok and len(tools.calls) == calls_after_p9
    assert fig_again.startswith('already read d1.p9.b4 in full above')
    assert 'view_image' in fig_again
    # Incomplete text block b3 (17 of 40 chars) -> still dispatched, NOT cached.
    part_again, ok = await course.call('read', {'block': 'd1.p9.b3'})
    assert ok and len(tools.calls) == calls_after_p9 + 1
    # Explicit start/end slice on a block -> never served from cache.
    await course.call('read', {'block': 'd1.p9.b3', 'start': 0, 'end': 5})
    assert len(tools.calls) == calls_after_p9 + 2
    # Mixed pages=[cached, new] skips re-executing the cached page while reading the other.
    mixed, ok = await course.call('read', {'pages': ['d1.p10', 'd1.p9']})
    assert ok and mixed.startswith('already read d1.p10') and '\n\nd1.p9 · ' in mixed


@pytest.mark.asyncio
async def test_show_page_requires_read_deduplicates_and_enforces_limit():
    tools = ViewFixture()
    course = CourseTools(tools, max_tool_calls=20)
    # Unread page is refused without dispatching.
    text, ok = await course.call('show_page', {'page': 'd1.p9', 'caption': 'Diagramme'})
    assert not ok and 'read d1.p9 before showing' in text
    assert course.shown_pages == [] and len(tools.calls) == 0

    # After reading p9 and p10, both can be shown with zero backend execute calls.
    await course.call('read', {'pages': ['d1.p9', 'd1.p10']})
    calls = len(tools.calls)
    t1, ok1 = await course.call('show_page', {'page': 'd1.p9', 'caption': 'Schéma 1'})
    assert ok1 and t1 == 'shown d1.p9 · Algebre.pdf · page 9 (will appear below your answer)'
    assert len(tools.calls) == calls and len(course.shown_pages) == 1
    assert course.shown_pages[0] == {
        'document_id': str(tools.doc), 'revision_id': str(tools.rev),
        'filename': 'Algebre.pdf', 'page_no': 9, 'caption': 'Schéma 1',
    }
    # Showing the same page again deduplicates and updates caption.
    t_dup, ok_dup = await course.call('show_page', {'page': 'd1.p9', 'caption': 'Schéma mis à jour'})
    assert ok_dup and t_dup == 'already showing d1.p9 below the answer.'
    assert len(course.shown_pages) == 1 and course.shown_pages[0]['caption'] == 'Schéma mis à jour'
    # Second distinct page succeeds.
    t2, ok2 = await course.call('show_page', {'page': 'd1.p10'})
    assert ok2 and len(course.shown_pages) == 2
    assert course.visual_calls == 0
