"""Pure IR-to-database row mapping, asset planning, and report building for structured PDF ingestion."""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path

from backend.app.models import DocumentBlock, DocumentBlockAsset, DocumentPage
from backend.app.services import document_storage as storage
from backend.app.services.document_edits import CAPTION_UNCHECKED
from backend.worker.document_ir import ParsedDocument, ParseIssue
from backend.worker.queue import StructuredClaim

PDF_PIPELINE_VERSION = 'm3a-pdf-1'

# IR asset kinds to database asset kinds. Written out so that a new IR kind
# fails here instead of reaching the database under a wrong name.
DB_ASSET_KIND = {
    'embedded_image': 'embedded_image',
    'formula_source': 'formula_source',
    'page_preview': 'page_preview',
    'figure_preview': 'figure_preview',
    'preview_pdf': 'pdf_preview',
}
EXTENSION = {
    'image/png': '.png', 'image/jpeg': '.jpg', 'image/gif': '.gif', 'image/svg+xml': '.svg',
    'image/bmp': '.bmp', 'image/tiff': '.tif', 'image/webp': '.webp', 'image/x-wmf': '.wmf',
    'image/x-emf': '.emf', 'application/pdf': '.pdf', 'application/mathml+xml': '.mml',
}
# A block with one of these open issues, or with no text, waits for a person
# before it may be searched. Other issues stay visible on a searchable block.
REVIEW_CODES = ('extraction_failure', 'source_identity_conflict', 'content_review')

# A slide's navigation bar, author and title are repeated on many pages. Such a
# text, found on this many pages or more, is a template: not searched (the
# block stays in the document; the teacher can put it back into search). One
# found on fewer pages stays searchable, since MinerU may mark content as a header.
REPEATED_NAVIGATION_PAGES = 3


class JobFailed(Exception):
    """The source cannot be processed. Retrying would give the same answer."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass
class ParseOutcome:
    document: ParsedDocument
    render: dict
    mapping: dict | None
    preview_mapping_valid: bool


@dataclass
class PlannedAsset:
    ir_id: str
    db_id: uuid.UUID
    kind: str
    mime: str
    sha256: str
    access_class: str
    width: int | None
    height: int | None
    payload: bytes | Path
    key: str | None = None
    reuse: bool = False


def db_id(ir_id: str) -> uuid.UUID:
    """IR page and block ids are 32 hex characters: exactly one UUID."""
    return uuid.UUID(hex=ir_id)


def asset_db_id(source_version_id: uuid.UUID, ir_asset_id: str) -> uuid.UUID:
    # Asset ids are global in the database. The same file uploaded to two
    # documents has two sources, so its assets must not share an id.
    return uuid.uuid5(source_version_id, ir_asset_id)


def build_report(outcome: ParseOutcome) -> dict:
    """The revision report. Counts and issues only: no notes, no file paths."""
    doc = outcome.document
    return {
        'pipeline_version': PDF_PIPELINE_VERSION,
        'schema_version': doc.schema_version,
        'reader_version': doc.reader_version,
        'identity_version': doc.identity_version,
        'config_hash': doc.config_hash,
        # parse_quality is about the parse only. It is never "failed": a file
        # that cannot be read at all fails the revision instead.
        'parse_quality': doc.parse_quality(),
        'source_sha256': doc.source_sha256,
        'source_slide_count': doc.source_slide_count,
        'visible_slide_count': len(doc.pages),
        'hidden_slide_count': len(doc.hidden_slide_numbers),
        'notes_slide_count': doc.notes_slide_count,
        'fonts': list(doc.fonts),
        'external_references': list(doc.external_references),
        'limit_hits': [dict(hit) for hit in doc.limit_hits],
        'totals': doc.totals(),
        'issues': [issue.to_dict() for issue in doc.issues],
        'render': outcome.render,
        'preview_mapping': outcome.mapping,
        'preview_mapping_valid': outcome.preview_mapping_valid,
        'source_coverage_complete': doc.parse_quality() == 'complete',
        'index_ready': False,
        'next_step': 'index',
    }


def plan_assets(outcome: ParseOutcome, claim: StructuredClaim) -> list[PlannedAsset]:
    planned = []
    for asset in outcome.document.assets:
        if asset.data is not None:
            payload = asset.data
        elif asset.kind in ('preview_pdf', 'page_preview', 'figure_preview') and asset.source_entry:
            payload = Path(asset.source_entry)  # a checked file inside this job's task directory
        else:
            raise JobFailed('asset_without_bytes')
        db_asset_id = asset_db_id(claim.source_version_id, asset.asset_id)
        planned.append(PlannedAsset(
            ir_id=asset.asset_id, db_id=db_asset_id, kind=DB_ASSET_KIND[asset.kind], mime=asset.mime,
            sha256=asset.sha256, access_class=asset.access_class, width=asset.width_px,
            height=asset.height_px, payload=payload,
            key=storage.asset_key(claim.document_id, claim.lock_token, db_asset_id,
                                  EXTENSION.get(asset.mime, '.bin'))))
    return planned


def _index_state(block) -> str:
    if not (block.content or '').strip():
        return 'needs_review'
    if any(issue.resolution == 'pending' and issue.code in REVIEW_CODES for issue in block.issues):
        return 'needs_review'
    return 'searchable'


def _page_issues(page, mapping: dict | None) -> list[dict]:
    issues = [issue.to_dict() for issue in page.issues]
    entry = next((e for e in (mapping or {}).get('entries', []) if e['page_id'] == page.page_id), None)
    if entry and entry['check'] != 'anchor_unique_match' and not any(
            i['code'] == 'preview_mapping_failed' for i in issues):
        # The reader keeps "anchor found but not unique" out of its issue list.
        # A stored page needs the reason on the page itself.
        issues.append(ParseIssue(code='preview_mapping_failed', scope='page', page_id=page.page_id,
                                 message=entry['reason'] or 'the preview page of this slide is not proven',
                                 detail={'check': entry['check']}).to_dict())
    return issues


def _navigation_key(block) -> str:
    return ' '.join((block.content or '').split()).casefold() if block.kind == 'navigation' else ''


def repeated_navigation(document) -> dict[str, int]:
    """Navigation texts (normalized) found on REPEATED_NAVIGATION_PAGES pages
    or more, with their page count."""
    pages: dict[str, set] = {}
    for page in document.pages:
        for block in page.blocks:
            key = _navigation_key(block)
            if key:
                pages.setdefault(key, set()).add(page.source_slide_no)
    return {key: len(found) for key, found in pages.items() if len(found) >= REPEATED_NAVIGATION_PAGES}


def rows_for(outcome: ParseOutcome, claim: StructuredClaim, assets: list[PlannedAsset]):
    """Pages, blocks and block-asset links for one revision, from the IR."""
    by_ir = {asset.ir_id: asset for asset in assets}
    rev, src = claim.revision_id, claim.source_version_id
    pages, blocks, links = [], [], []
    repeated = repeated_navigation(outcome.document)
    for page in outcome.document.pages:
        preview = by_ir.get(page.preview_asset_id) if page.preview_asset_id else None
        pages.append(DocumentPage(
            revision_id=rev, source_version_id=src, page_id=db_id(page.page_id),
            order_index=page.order_index, source_slide_no=page.source_slide_no,
            preview_page_no=page.preview_page_no, title=page.title or None, state=page.state,
            issues=_page_issues(page, outcome.mapping), width=page.width_cm, height=page.height_cm,
            preview_asset_id=preview.db_id if preview else None))
        for block in page.blocks:
            # A picture's caption is its unchecked model description. MinerU's
            # own picture text stays raw data (model_candidate), never searched.
            description = (block.caption or '').strip() if block.kind == 'figure' else ''
            structure = {'table_data': block.table_data, 'model_candidate': block.model_candidate,
                         'figure_type': block.figure_type, 'group_path': list(block.group_path),
                         'preview_required': block.preview_required,
                         'preview_object_id': block.preview_object_id,
                         'preview_scope': block.preview_scope}
            if description:
                structure[CAPTION_UNCHECKED] = True
                structure['caption'] = block.caption_source
            index_state = _index_state(block)
            on_pages = repeated.get(_navigation_key(block))
            if on_pages and index_state == 'searchable':
                # By the reader, not a teacher: 'by' is None (document_edits._teacher_changed).
                index_state = 'excluded'
                structure['exclusion'] = {'by': None, 'at': None, 'reason': 'repeated_navigation',
                                          'pages': on_pages}
            blocks.append(DocumentBlock(
                revision_id=rev, source_version_id=src, block_id=db_id(block.block_id),
                page_id=db_id(page.page_id), order_index=block.order_index, kind=block.kind,
                content=block.content, content_format=block.content_format, source_text=block.source_text,
                source_ref=block.source_ref.to_dict(), section_path=list(block.section_path),
                content_description=description or None, description_origin='model' if description else 'none',
                source_completeness=block.source_completeness,
                index_state=index_state, issues=[issue.to_dict() for issue in block.issues],
                edited_by_teacher=False, structure=structure))
            for ir_asset_id in dict.fromkeys(block.asset_ids):
                links.append(DocumentBlockAsset(
                    revision_id=rev, source_version_id=src, block_id=db_id(block.block_id),
                    asset_id=by_ir[ir_asset_id].db_id, role='primary',
                    bbox=list(block.source_ref.bbox) if block.source_ref.bbox else None))
    return pages, blocks, links
