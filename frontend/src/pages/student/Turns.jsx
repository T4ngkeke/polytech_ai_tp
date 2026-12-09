/**
 * Turns.jsx — the conversation of the new student chat: each turn is the
 * student's question (right, light bubble; edit and copy; versions ‹ 1/2 ›)
 * and the answer (no bubble): the process line (with the Python runs' code
 * and output, closed), the draft while sources are checked, the answer with
 * [E#] / [W#] pills, the figures the runs drew, the course and web sources,
 * the "not from the course" labels, the action row, and the suggested
 * follow-ups under the last answer.
 */
import { lazy, memo, Suspense, useCallback, useMemo, useState } from 'react';
import toast from 'react-hot-toast';
import Icon from '../../components/Icon';
import { useT } from '../../lib/i18n';
import { formatAnswerForCopy, formatCiteBadge, linkCitations, linkWeb } from '../../lib/citations';
import { runPython } from '../../lib/python';
import { FeedbackButtons, sourceOf } from '../../components/ChatMessage';
import { ProcessLine, RunFigures, ShownPages, Sources } from './TurnParts';

const loadContent = () => import('../../components/MessageContent');
const MessageContent = lazy(loadContent);
export const preloadContent = loadContent;

function ActionButton({ icon, label, onClick }) {
  return (
    <button type="button" onClick={onClick} aria-label={label} title={label}
      className="rounded-md p-1.5 text-cream-muted hover:bg-ink-hover hover:text-cream">
      <Icon name={icon} className="h-4 w-4" />
    </button>
  );
}

function VersionSwitch({ index, count, onChange }) {
  const t = useT();
  if (count < 2) return null;
  return (
    <span className="inline-flex items-center text-[12.5px] tabular-nums text-cream-muted">
      <button type="button" aria-label={t('version.prev')} disabled={index === 0} onClick={() => onChange(index - 1)}
        className="rounded p-1 hover:text-cream disabled:opacity-30"><Icon name="chevronLeft" className="h-3.5 w-3.5" /></button>
      {index + 1}/{count}
      <button type="button" aria-label={t('version.next')} disabled={index === count - 1} onClick={() => onChange(index + 1)}
        className="rounded p-1 hover:text-cream disabled:opacity-30"><Icon name="chevronRight" className="h-3.5 w-3.5" /></button>
    </span>
  );
}

function copyText(t, text) {
  const done = () => toast.success(t('copied'));
  if (navigator.clipboard?.writeText) navigator.clipboard.writeText(text).then(done).catch(() => {});
  else {
    const area = document.createElement('textarea');
    area.value = text;
    document.body.appendChild(area);
    area.select();
    try { document.execCommand('copy'); done(); } catch { /* nothing */ }
    area.remove();
  }
}

/* ── The answer ── */

export const Answer = memo(function Answer({ answer, live, isLast, sessionId, onOpenSource, onPick, onType,
  onRegenerate, onSearchCourse, onDeep, onFollowUp, onAskAgain, canRunCode, rateable }) {
  const t = useT();
  const citations = answer.citations;
  const onCite = useCallback((ids) => {
    const labels = ids.split(',');
    const c = citations?.find((x) => x.label === labels[0]);
    if (c && c.available && sessionId) onOpenSource({ ...sourceOf(citations, c, sessionId, labels), messageId: answer.id });
  }, [citations, sessionId, onOpenSource, answer.id]);
  const multiDoc = useMemo(
    () => new Set((citations || []).map((c) => c.document_id).filter(Boolean)).size > 1,
    [citations],
  );
  const citeInfo = useCallback((ids) => {
    const c = citations?.find((x) => x.label === ids.split(',')[0]);
    if (!c) return null;
    const page = c.pdf_page_no ?? c.page_no;
    return {
      filename: c.filename,
      page,
      badge: formatCiteBadge({ filename: c.filename, page }, multiDoc),
      text: (c.text || c.snippet || '').slice(0, 320),
      documentId: c.available ? c.document_id : null,
      revisionId: c.available ? c.revision_id : null,
      sessionId: c.available ? sessionId : null,
    };
  }, [citations, multiDoc, sessionId]);
  const webSources = useMemo(() => new Map((answer.web_sources || []).map((w) => [w.id, w])), [answer.web_sources]);
  const content = useMemo(() => {
    let text = answer.content || '';
    if (citations?.length) {
      const usable = citations.filter((c) => c.available && c.label);
      const pageOf = new Map(usable.map((c) => [c.label, `${c.document_id}:${c.revision_id || ''}:${c.pdf_page_no ?? c.page_no}`]));
      text = linkCitations(text, new Set(pageOf.keys()), pageOf, true);
    }
    return linkWeb(text, new Set(webSources.keys()));
  }, [answer.content, citations, webSources]);
  const onRun = useMemo(() => (canRunCode ? (code, onPhase) => runPython(code, { onPhase }) : null), [canRunCode]);
  const hasText = !!answer.content;
  return (
    <div className="group/answer">
      <ProcessLine answer={answer} live={live && !hasText} />
      {live && !hasText && answer.draft && (
        <div>
          <div className="opacity-70">
            <Suspense fallback={<p className="whitespace-pre-wrap text-[16px] leading-[1.75]">{answer.draft}</p>}>
              <MessageContent content={answer.draft} streaming />
            </Suspense>
          </div>
          <p className="mt-2 text-[12.5px] text-cream-muted">{t('draft.note')}</p>
        </div>
      )}
      {live && !hasText && !answer.draft && answer.draft_revised && (
        <p className="text-[13px] italic text-cream-muted">{t('draft.revising')}</p>
      )}
      {hasText ? (
        <Suspense fallback={<p className="whitespace-pre-wrap text-[16px] leading-[1.75]">{answer.content}</p>}>
          <MessageContent content={content} onCite={onCite} citeInfo={citeInfo} webSources={webSources} onRun={onRun} />
        </Suspense>
      ) : !live && (
        <p className="text-[14px] italic text-cream-muted">
          {t(answer.stopped_elsewhere ? 'answer.stoppedElsewhere' : 'answer.none')}{' '}
          {onAskAgain && <button type="button" onClick={onAskAgain} className="not-italic text-cream underline">{t('answer.askAgain')}</button>}
        </p>
      )}
      <RunFigures answer={answer} />
      {hasText && <ShownPages answer={answer} sessionId={sessionId} onOpenSource={onOpenSource} />}
      {answer.clarification?.options?.length > 0 && (
        <div className="mt-3 flex flex-wrap items-center gap-2" role="group" aria-label={t('clarify.options')}>
          {answer.clarification.options.map((option) => (
            <button key={option} type="button" disabled={!onPick} onClick={() => onPick?.(option)}
              className="rounded-full border border-border-strong px-3.5 py-1.5 text-[14px] text-cream hover:bg-ink-hover disabled:opacity-50">
              {option}
            </button>
          ))}
          {onPick && <button type="button" onClick={onType} className="text-[13px] text-cream-secondary underline">{t('clarify.type')}</button>}
        </div>
      )}
      {hasText && <Sources answer={answer} sessionId={sessionId} onOpenSource={onOpenSource} />}
      {hasText && !live && answer.course_use === 'none' && !answer.clarification && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <span className="rounded-full bg-warn-soft px-2.5 py-0.5 text-[12.5px] text-gold">{t('use.none')}</span>
          {isLast && onSearchCourse && <button type="button" onClick={onSearchCourse} className="text-[13px] text-cream-secondary underline hover:text-cream">{t('use.searchCourse')}</button>}
        </div>
      )}
      {hasText && !live && answer.course_use === 'not_found' && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <span className="rounded-full bg-warn-soft px-2.5 py-0.5 text-[12.5px] text-gold">{t('use.notFound')}</span>
          {isLast && onDeep && <button type="button" onClick={onDeep} className="text-[13px] text-cream-secondary underline hover:text-cream">{t('use.deep')}</button>}
        </div>
      )}
      {hasText && !live && (
        <div className={`mt-2 flex items-center gap-0.5 ${isLast ? '' : 'opacity-0 group-hover/answer:opacity-100 focus-within:opacity-100'}`}>
          <ActionButton icon="copy" label={t('copy')} onClick={() => copyText(t, formatAnswerForCopy(answer.content, citations))} />
          {isLast && onRegenerate && <ActionButton icon="refresh" label={t('regenerate')} onClick={onRegenerate} />}
          {rateable && <FeedbackButtons messageId={answer.id} initial={answer.feedback} />}
        </div>
      )}
      {isLast && !live && answer.follow_ups?.length > 0 && (
        <div className="mt-5">
          <div className="mb-1 text-[13px] text-cream-muted">{t('followups')}</div>
          {answer.follow_ups.map((f) => (
            <button key={f} type="button" onClick={() => onFollowUp(f)}
              className="flex w-full items-center gap-2 border-t border-border-subtle py-2.5 text-left text-[14.5px] text-cream-secondary hover:text-cream">
              <Icon name="chevronRight" className="h-4 w-4 shrink-0 text-cream-muted" />
              <span>{f}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
});

/* ── The question ── */

function AttachmentThumb({ item }) {
  const [src, setSrc] = useState(null);
  useEffect(() => {
    if (item.thumb) { setSrc(item.thumb); return undefined; }
    if (item.kind !== 'file' || !/\.(png|jpe?g|gif|webp)$/i.test(item.name || '')) return undefined;
    let url;
    let current = true;
    api.raw(`/api/files/${item.id}/content`).then(async (r) => {
      if (!r.ok || !current) return;
      url = URL.createObjectURL(await r.blob());
      if (current) setSrc(url);
    }).catch(() => {});
    return () => { current = false; if (url) URL.revokeObjectURL(url); };
  }, [item]);
  return src ? <img src={src} alt={item.name} className="h-20 max-w-[160px] rounded-xl object-cover" /> : null;
}

export function Question({ question, canEdit, onEdit, versions }) {
  const t = useT();
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(question.content);
  const attachments = question.attachments || [];
  const images = attachments.filter((a) => a.thumb || (a.kind === 'file' && /\.(png|jpe?g|gif|webp)$/i.test(a.name || '')));
  const others = attachments.filter((a) => !images.includes(a));
  if (editing) {
    return (
      <div className="ml-auto w-full max-w-[75%] rounded-2xl bg-ink-hover p-3">
        <textarea autoFocus value={text} onChange={(e) => setText(e.target.value)} rows={3} aria-label={t('edit')}
          className="w-full resize-y bg-transparent text-[15.5px] text-cream outline-none" />
        <div className="mt-2 flex justify-end gap-2">
          <button type="button" onClick={() => { setEditing(false); setText(question.content); }}
            className="rounded-full px-3 py-1.5 text-[13px] text-cream-secondary hover:bg-ink-elevated">{t('cancel')}</button>
          <button type="button" disabled={!text.trim()} onClick={() => { setEditing(false); onEdit(text); }}
            className="rounded-full bg-ink px-3 py-1.5 text-[13px] text-on-ink disabled:opacity-40">{t('send')}</button>
        </div>
      </div>
    );
  }
  return (
    <div className="group/question flex flex-col items-end">
      {images.length > 0 && <div className="mb-1.5 flex flex-wrap justify-end gap-2">{images.map((a) => <AttachmentThumb key={a.id} item={a} />)}</div>}
      {others.length > 0 && (
        <div className="mb-1.5 flex flex-wrap justify-end gap-1.5">
          {others.map((a) => (
            <span key={`${a.kind}-${a.id}`} className="inline-flex max-w-[220px] items-center gap-1.5 rounded-lg border border-border-default px-2 py-1 text-[12.5px] text-cream-secondary">
              <Icon name={a.kind === 'document' ? 'book' : a.kind === 'session' ? 'message' : 'file'} className={`h-3.5 w-3.5 ${a.kind === 'document' ? 'text-cyan' : ''}`} />
              <span className="truncate">{a.name}</span>
            </span>
          ))}
        </div>
      )}
      {question.content && (
        <div className="max-w-[75%] whitespace-pre-wrap break-words rounded-[20px] bg-ink-hover px-4 py-2.5 text-[15.5px] leading-relaxed text-cream">
          {question.content}
        </div>
      )}
      <div className="mt-1 flex items-center gap-0.5">
        {versions}
        <span className="flex items-center gap-0.5 opacity-0 group-hover/question:opacity-100 focus-within:opacity-100">
        {canEdit && <ActionButton icon="pencil" label={t('edit')} onClick={() => setEditing(true)} />}
        <ActionButton icon="copy" label={t('copy')} onClick={() => copyText(t, question.content)} />
        </span>
      </div>
    </div>
  );
}

export { VersionSwitch };
