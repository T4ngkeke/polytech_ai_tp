/**
 * TurnParts.jsx — presentational subcomponents rendered inside student chat turns:
 * ProcessLine (with live elapsed timer), Python run details/figures, ShownPages, and Sources.
 */
import { useEffect, useState } from 'react';
import api from '../../lib/api';
import Icon from '../../components/Icon';
import { useT } from '../../lib/i18n';
import { distinctImages, groupCitations } from '../../lib/citations';
import { processSummary } from '../../lib/turns';
import { outputParts } from '../../lib/python';
import { usePageImage } from '../../lib/sourcePdf';
import { VisualEvidenceCard, sourceOf } from '../../components/ChatMessage';

/* ── Process line ── */

function stepText(t, s) {
  switch (s.tool) {
    case 'search': return t('step.search', { q: s.query }) + (s.count != null ? ` · ${t('step.found', { n: s.count })}` : '');
    case 'grep': return t('step.grep', { q: s.query });
    case 'open': return s.file ? t('step.open', { file: s.file }) : t('step.readFailed');
    case 'read': return s.file ? t('step.read', { file: s.file, page: s.page ?? '?' }) : t('step.readFailed');
    case 'show_page': return s.file ? t('step.showPage', { file: s.file, page: s.page ?? '?' }) : t('step.readFailed');
    case 'view_image': return t('step.image', { file: s.file || '' });
    case 'search_web': return t('step.web', { q: s.query }) + (s.count != null ? ` · ${t('step.webFound', { n: s.count })}` : '');
    case 'fetch_url': { let host = s.url; try { host = new URL(s.url).hostname; } catch { /* keep */ } return t('step.fetch', { url: host }); }
    case 'execute_code': return t('step.code');
    case 'read_file': return s.file ? t('step.readFile', { file: s.file }) : t('step.readFileFailed');
    case 'grep_file': return t('step.grepFile', { q: s.query });
    default: return s.tool;
  }
}

const PHASE_KEYS = {
  thinking: 'phase.thinking',
  finding: 'phase.finding',
  reading: 'phase.reading',
  checking_image: 'phase.image',
  checking_sources: 'phase.checking',
  searching_web: 'phase.web',
  running_code: 'phase.code',
};

export function ProcessLine({ answer, live }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const startedAt = answer.started_at;
  useEffect(() => {
    if (!live) { setElapsed(0); return undefined; }
    const origin = startedAt || Date.now();
    const tick = () => setElapsed(Math.max(0, Math.floor((Date.now() - origin) / 1000)));
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [live, startedAt]);
  const steps = answer.steps || [];
  const phase = (answer.phases || []).at(-1);
  const { runs, stored } = answerRuns(answer);
  if (live) {
    return (
      <div className="mb-3 space-y-1 text-[13.5px] text-cream-secondary" role="status" aria-live="polite">
        {steps.map((s, i) => (
          <div key={i} className="flex items-center gap-2">
            <Icon name="check" className="h-3.5 w-3.5 text-cream-muted" />
            <span className="truncate">{stepText(t, s)}</span>
          </div>
        ))}
        <div className="flex items-center gap-2">
          <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-cream-faint border-t-cream-secondary" />
          <span>
            {t(PHASE_KEYS[phase] || 'phase.thinking')}
            {elapsed >= 2 && <span className="ml-1.5 text-[12.5px] tabular-nums text-cream-muted">· {t('sum.seconds', { n: elapsed })}</span>}
          </span>
        </div>
        <RunsToggle runs={runs} stored={stored} />
      </div>
    );
  }
  const sum = processSummary(answer);
  const parts = [];
  if (sum.searched) parts.push(sum.pages ? t('sum.searchedPages', { n: sum.pages }) : t('sum.searched'));
  else if (sum.courseUse === 'none') parts.push(t('sum.noSearch'));
  if (sum.web) parts.push(t('sum.web'));
  if (sum.code) parts.push(t('sum.code', { n: sum.code }));
  if (sum.seconds) parts.push(t('sum.seconds', { n: sum.seconds }));
  if (!parts.length) return null;
  return (
    <div className="mb-2">
      <button type="button" onClick={() => setOpen(!open)} disabled={!steps.length && !runs.length}
        className="inline-flex items-center gap-1 text-[13px] text-cream-muted hover:text-cream-secondary disabled:hover:text-cream-muted">
        {parts.join(' · ')}
        {(steps.length > 0 || runs.length > 0) && <Icon name={open ? 'chevronDown' : 'chevronRight'} className="h-3.5 w-3.5" />}
      </button>
      {open && (
        <div className="mt-1.5 space-y-1 border-l border-border-default pl-3 text-[13px] text-cream-secondary">
          {steps.map((s, i) => <div key={i} className="truncate">{stepText(t, s)}</div>)}
          <RunsToggle runs={runs} stored={stored} />
        </div>
      )}
    </div>
  );
}

/* ── Python runs & figures ── */

/** An image a Python run printed, saved as a chat file (fetched with the session token). */
function StoredImage({ fileId }) {
  const t = useT();
  const [src, setSrc] = useState(null);
  useEffect(() => {
    let url;
    let current = true;
    api.raw(`/api/files/${fileId}/content`).then(async (r) => {
      if (!r.ok || !current) return;
      url = URL.createObjectURL(await r.blob());
      if (current) setSrc(url);
    }).catch(() => {});
    return () => { current = false; if (url) URL.revokeObjectURL(url); };
  }, [fileId]);
  return src ? <img src={src} alt={t('code.figure')} className="max-h-[28rem] max-w-full" /> : null;
}

// The note the backend writes in a stored run's output where a figure was (agent/tools/code.py).
const FIGURE_NOTE = /\[image \d+ shown to the student under (?:the code|your answer)\]\n?/g;

/** The runs to show: the stored ones once the answer is saved, else the ones the page saw. */
function answerRuns(answer) {
  const stored = answer.code_runs?.length ? answer.code_runs : null;
  return { runs: stored || answer.live_runs || [], stored: !!stored };
}

/** One Python run in the process: its code, its text output and errors.
 * Its figures are under the answer (RunFigures). */
function RunDetail({ run, stored }) {
  const t = useT();
  const busy = run.status === 'loading' || run.status === 'running';
  const parts = stored ? [] : [...outputParts(run.stdout), ...outputParts(run.result && run.result !== 'None' ? run.result : '')];
  const text = stored
    ? [(run.stdout || '').replace(FIGURE_NOTE, '').trim(), run.result && run.result !== 'None' ? run.result : ''].filter(Boolean).join('\n')
    : parts.filter((p) => p.kind === 'text').map((p) => p.text).join('\n');
  const figures = stored ? (run.images?.length || 0) : parts.filter((p) => p.kind === 'image').length;
  const error = run.error || run.stderr;
  return (
    <div className="mt-2 overflow-hidden rounded-xl bg-[#0f1115]">
      <pre className="overflow-x-auto px-4 py-3 font-mono text-[12.5px] leading-relaxed text-white/85"><code>{run.code}</code></pre>
      <div className="border-t border-white/10 bg-[#16181d] px-4 py-3 text-[12.5px]">
        {busy ? <span className="font-mono text-white/60">{t(`code.${run.status}`)}</span> : (
          <>
            {text && <pre className="whitespace-pre-wrap font-mono text-white/85">{text}</pre>}
            {figures > 0 && <p className="text-white/60">{t('code.figureBelow')}</p>}
            {error && <pre className="mt-1 whitespace-pre-wrap font-mono text-[#fca5a5]">{error}</pre>}
            {run.status === 'timeout' && <p className="font-mono text-[#fca5a5]">{t(run.where === 'server' ? 'code.timeoutServer' : 'code.timeout')}</p>}
            {!text && !figures && !error && run.status !== 'timeout' && <span className="font-mono text-white/50">{t('code.noOutput')}</span>}
          </>
        )}
        <div className="mt-2 text-[11px] text-white/40">{t(run.where === 'server' ? 'code.footerServer' : 'code.footer')}</div>
      </div>
    </div>
  );
}

/** "Code and output" in the process line: the runs, closed until asked. */
function RunsToggle({ runs, stored }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  if (!runs.length) return null;
  return (
    <div>
      <button type="button" onClick={() => setOpen(!open)} aria-expanded={open}
        className="inline-flex items-center gap-1 text-[13px] text-accent hover:text-accent-hover">
        <Icon name="terminal" className="h-3.5 w-3.5" />
        {t('code.details')}{runs.length > 1 ? ` (${runs.length})` : ''}
        <Icon name={open ? 'chevronDown' : 'chevronRight'} className="h-3.5 w-3.5" />
      </button>
      {open && runs.map((run) => <RunDetail key={run.id} run={run} stored={stored} />)}
    </div>
  );
}

/** The figures the runs drew, under the answer: what the student asked to see. */
export function RunFigures({ answer }) {
  const t = useT();
  const { runs, stored } = answerRuns(answer);
  const figures = stored
    ? runs.flatMap((run) => (run.images || []).map((id) => ({ key: id, id })))
    : runs.flatMap((run) => [...outputParts(run.stdout), ...outputParts(run.result && run.result !== 'None' ? run.result : '')]
      .filter((p) => p.kind === 'image').map((p, i) => ({ key: `${run.id}-${i}`, src: p.src })));
  if (!figures.length) return null;
  return (
    <div className="mt-3 flex flex-col items-start gap-3">
      {figures.map((f) => (
        <figure key={f.key} className="m-0 overflow-hidden rounded-xl border border-border-subtle bg-white p-2">
          {f.id ? <StoredImage fileId={f.id} /> : <img src={f.src} alt={t('code.figure')} className="max-h-[28rem] max-w-full" />}
          <figcaption className="px-1 pt-1 text-[12px] text-cream-muted">{t('code.figure')}</figcaption>
        </figure>
      ))}
    </div>
  );
}

/* ── Course slides & sources ── */

/** One course slide shown directly below the answer via show_page; click opens SourcePanel. */
function CourseSlideCard({ slide, sessionId, citations, messageId, onOpenSource }) {
  const t = useT();
  const { imageUrl, error } = usePageImage(slide.document_id, slide.revision_id, slide.page_no, sessionId);
  if (error || !sessionId) return null;
  const open = () => {
    const sameFile = (citations || []).filter((c) => c.document_id === slide.document_id
      && (c.revision_id || null) === (slide.revision_id || null));
    onOpenSource({
      documentId: slide.document_id,
      revisionId: slide.revision_id || null,
      filename: slide.filename || t('p.chat.source'),
      sessionId,
      page: slide.page_no,
      pages: groupCitations(sameFile)[0]?.pages || [{ pageNo: slide.page_no, labels: [], available: true }],
      citations: sameFile,
      focusLabels: null,
      messageId,
    });
  };
  return (
    <button type="button" onClick={open}
      title={t('cite.clickToOpen')}
      className="group flex flex-col overflow-hidden rounded-xl border border-border-subtle bg-ink-raised text-left transition-colors hover:border-cyan cursor-pointer">
      <div className="flex h-56 w-full items-center justify-center bg-white p-1.5">
        {imageUrl
          ? <img src={imageUrl} alt={`${slide.filename} p.${slide.page_no}`} className="max-h-52 w-full object-contain" />
          : <div className="h-44 w-full animate-pulse rounded bg-ink-surface/30" />}
      </div>
      <div className="border-t border-border-subtle px-3 py-2">
        <div className="flex items-center justify-between gap-2 text-[12px] font-medium text-cream">
          <span className="truncate">{slide.filename}</span>
          <span className="shrink-0 rounded bg-ink-surface px-1.5 py-0.5 text-[11px] text-cyan">p.{slide.page_no}</span>
        </div>
        {slide.caption && <p className="mt-0.5 line-clamp-2 text-[12px] text-cream-secondary">{slide.caption}</p>}
      </div>
    </button>
  );
}

/** Course slides explicitly chosen by the model (show_page) to illustrate the answer. */
export function ShownPages({ answer, sessionId, onOpenSource }) {
  const t = useT();
  const pages = answer.shown_pages || [];
  if (!pages.length || !sessionId) return null;
  return (
    <div className="mt-3">
      <div className="mb-1.5 text-[12.5px] font-medium text-cream-muted">{t('sources.shownPages')}</div>
      <div className={`grid gap-3 ${pages.length > 1 ? 'grid-cols-1 sm:grid-cols-2' : 'max-w-md grid-cols-1'}`}>
        {pages.map((slide) => (
          <CourseSlideCard key={`${slide.document_id}:${slide.page_no}`} slide={slide}
            sessionId={sessionId} citations={answer.citations} messageId={answer.id} onOpenSource={onOpenSource} />
        ))}
      </div>
    </div>
  );
}

export function Sources({ answer, sessionId, onOpenSource: openSource }) {
  const t = useT();
  // The answer's id goes with the page, so that the chat can record the opening.
  const onOpenSource = (source) => openSource({ ...source, messageId: answer.id });
  const files = groupCitations(answer.citations || []);
  const images = distinctImages(answer.citations || []);
  const web = answer.web_sources || [];
  if (!files.length && !web.length && !images.length) return null;
  return (
    <div className="mt-4 space-y-3">
      {images.length > 0 && (
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          {images.slice(0, 3).map((c) => (
            <VisualEvidenceCard key={c.asset_id} citation={c} sessionId={sessionId}
              onOpen={() => onOpenSource(sourceOf(answer.citations, c, sessionId))} />
          ))}
        </div>
      )}
      {files.length > 0 && (
        <div>
          <div className="mb-1.5 text-[12.5px] font-medium text-cream-muted">{t('sources.course')}</div>
          <div className="space-y-1">
            {files.map((file) => (
              <div key={file.key} className="flex flex-wrap items-center gap-1.5 text-[13.5px]">
                <Icon name="book" className="h-4 w-4 shrink-0 text-cyan" />
                <span className="max-w-[260px] truncate text-cream" title={file.filename}>{file.filename}</span>
                {file.newerRevision && <span className="text-[12px] text-cream-muted">· {t('sources.older')}</span>}
                {file.pages.map((page) => (page.available && sessionId ? (
                  <button key={page.pageNo} type="button"
                    onClick={() => onOpenSource({ ...sourceOf(answer.citations, answer.citations.find((c) =>
                      c.document_id === file.documentId && (c.revision_id || null) === file.revisionId), sessionId),
                      page: page.pageNo })}
                    className="rounded-md bg-ink-surface px-1.5 text-[12px] leading-5 text-cream-secondary hover:bg-ink-hover hover:text-cream">
                    {t('sources.page', { n: page.pageNo })}
                  </button>
                ) : (
                  <span key={page.pageNo} className="rounded-md border border-dashed border-border-default px-1.5 text-[12px] leading-[18px] text-cream-muted" title={t('sources.unavailable')}>
                    {t('sources.page', { n: page.pageNo })}
                  </span>
                )))}
              </div>
            ))}
          </div>
        </div>
      )}
      {web.length > 0 && (
        <div>
          <div className="mb-1.5 text-[12.5px] font-medium text-cream-muted">{t('sources.web')}</div>
          <div className="space-y-1">
            {web.map((w) => (
              <a key={w.id} href={w.url} target="_blank" rel="noreferrer noopener"
                className="flex items-center gap-1.5 text-[13.5px] text-cream-secondary hover:text-cream">
                <Icon name="globe" className="h-4 w-4 shrink-0 text-cream-muted" />
                <span className="truncate">{w.title || w.url}</span>
              </a>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
