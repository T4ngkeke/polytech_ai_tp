/**
 * HelpCenterModal.jsx — illustrated, trilingual (fr / en / zh) user guide
 * modal opened from the sidebar '?' button for both teachers and students.
 *
 * Pairs concise step-by-step walkthroughs directly with annotated UI
 * screenshots (numbered callouts + zoom lightbox) and supports clean full-guide
 * PDF export via window.print().
 */
import { useEffect, useRef, useState } from 'react';
import Icon from '../Icon';
import { useLanguage } from '../../lib/i18n';
import { printElement } from '../../lib/exportFile';
import { GUIDE_UI, GUIDES, pickLang } from './guideContent';
import { CalloutLegend, CalloutOverlay, GuideScreenshot, GuideVisual } from './GuideVisuals';

function StepCard({ step, idx, lang, ui, onZoom }) {
  const title = pickLang(step.title, lang);
  const desc = pickLang(step.desc, lang);
  const bullets = pickLang(step.bullets, lang);

  return (
    <section className="rounded-2xl border border-border-subtle bg-ink-base/50 p-4 sm:p-5 space-y-2.5">
      <div className="flex items-start gap-2.5">
        <span className="mt-0.5 inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-ink text-[12px] font-semibold text-on-ink">
          {idx + 1}
        </span>
        <div className="min-w-0 flex-1">
          <h4 className="text-[15px] font-semibold leading-snug text-cream">{title}</h4>
          {desc && (
            <p className="mt-1 text-[13.5px] leading-[1.65] text-cream-secondary">{desc}</p>
          )}
        </div>
      </div>

      {Array.isArray(bullets) && bullets.length > 0 && (
        <ul className="space-y-1.5 pl-8">
          {bullets.map((item, bIdx) => (
            <li key={bIdx} className="flex items-start gap-2 text-[13px] leading-[1.6] text-cream">
              <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-cyan" />
              <span>{item}</span>
            </li>
          ))}
        </ul>
      )}

      {step.screenshot && (
        <GuideScreenshot
          screenshot={step.screenshot}
          lang={lang}
          zoomHint={ui.zoomHint}
          showMarkersLabel={ui.showMarkers}
          hideMarkersLabel={ui.hideMarkers}
          onZoom={onZoom}
        />
      )}
    </section>
  );
}

function SectionBody({ section, lang, ui, onZoom }) {
  const paragraphs = pickLang(section.paragraphs, lang);
  const bullets = pickLang(section.bullets, lang);
  const tip = pickLang(section.tip, lang);
  const warning = pickLang(section.warning, lang);
  const steps = Array.isArray(section.steps) ? section.steps : [];

  return (
    <article className="guide-section-article space-y-4">
      <div>
        <h3 className="flex items-center gap-2.5 text-[18px] font-semibold tracking-tight text-cream">
          <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-ink-surface text-cyan">
            <Icon name={section.icon} className="h-4 w-4" />
          </span>
          {pickLang(section.title, lang)}
        </h3>
        {section.summary && (
          <p className="mt-1.5 text-[14px] leading-relaxed text-cream-secondary">
            {pickLang(section.summary, lang)}
          </p>
        )}
      </div>

      {section.visual && <GuideVisual name={section.visual} lang={lang} />}

      {Array.isArray(paragraphs) && paragraphs.map((p, idx) => (
        <p key={idx} className="text-[14px] leading-[1.7] text-cream">
          {p}
        </p>
      ))}

      {Array.isArray(bullets) && bullets.length > 0 && (
        <ul className="space-y-2 pl-1">
          {bullets.map((item, idx) => (
            <li key={idx} className="flex items-start gap-2.5 text-[13.5px] leading-[1.65] text-cream">
              <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-cyan" />
              <span>{item}</span>
            </li>
          ))}
        </ul>
      )}

      {steps.length > 0 && (
        <div className="space-y-4">
          {steps.map((step, idx) => (
            <StepCard key={idx} step={step} idx={idx} lang={lang} ui={ui} onZoom={onZoom} />
          ))}
        </div>
      )}

      {section.screenshot && (
        <GuideScreenshot
          screenshot={section.screenshot}
          lang={lang}
          zoomHint={ui.zoomHint}
          showMarkersLabel={ui.showMarkers}
          hideMarkersLabel={ui.hideMarkers}
          onZoom={onZoom}
        />
      )}

      {tip && (
        <div className="flex items-start gap-2.5 rounded-xl border border-cyan/30 bg-cyan/5 px-3.5 py-3 text-[13px] leading-relaxed text-cream">
          <Icon name="sparkles" className="mt-0.5 h-4 w-4 shrink-0 text-cyan" />
          <div>
            <span className="font-semibold text-cyan">{ui.tipLabel} · </span>
            {tip}
          </div>
        </div>
      )}

      {warning && (
        <div className="flex items-start gap-2.5 rounded-xl border border-border-default bg-ink-surface px-3.5 py-3 text-[13px] leading-relaxed text-cream">
          <Icon name="warning" className="mt-0.5 h-4 w-4 shrink-0 text-gold" />
          <div>
            <span className="font-semibold text-gold">{ui.warningLabel} · </span>
            {warning}
          </div>
        </div>
      )}
    </article>
  );
}

export default function HelpCenterModal({ role = 'student', onClose, onStartTour }) {
  const lang = useLanguage();
  const ui = GUIDE_UI[lang] || GUIDE_UI.fr;
  const sections = GUIDES[role] || GUIDES.student;
  const [activeId, setActiveId] = useState(sections[0]?.id || '');
  const [zoomed, setZoomed] = useState(null);
  const [zoomHoverIdx, setZoomHoverIdx] = useState(null);
  const printRef = useRef(null);
  const mainRef = useRef(null);

  const activeIndex = Math.max(0, sections.findIndex((s) => s.id === activeId));
  const active = sections[activeIndex] || sections[0];
  const prevSection = activeIndex > 0 ? sections[activeIndex - 1] : null;
  const nextSection = activeIndex < sections.length - 1 ? sections[activeIndex + 1] : null;
  const title = role === 'teacher' ? ui.teacherTitle : ui.studentTitle;
  const subtitle = role === 'teacher' ? ui.teacherSubtitle : ui.studentSubtitle;

  const selectSection = (id) => {
    setActiveId(id);
    if (mainRef.current) mainRef.current.scrollTop = 0;
  };

  const handlePrint = () => {
    if (printRef.current) {
      printElement(printRef.current, `${title} - Edu-LLM`);
    } else {
      window.print();
    }
  };

  useEffect(() => {
    const onKey = (e) => {
      if (e.key !== 'Escape') return;
      if (zoomed) setZoomed(null);
      else onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [zoomed, onClose]);

  const replayTour = () => {
    onClose();
    onStartTour?.();
  };

  return (
    <div
      className="guide-print-root fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-3 sm:p-5 backdrop-blur-[2px]"
      onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      <div className="guide-print-sheet flex h-[90vh] max-h-[860px] w-full max-w-[1060px] flex-col overflow-hidden rounded-2xl border border-border-subtle bg-ink-deep shadow-elevated">
        {/* Top bar */}
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-border-subtle bg-ink-base/70 px-5 py-3.5">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <Icon name="help" className="h-5 w-5 text-cyan" />
              <h2 className="text-[16px] font-semibold text-cream">{title}</h2>
            </div>
            <p className="mt-0.5 truncate text-[12.5px] text-cream-secondary">{subtitle}</p>
          </div>
          <div className="print:hidden flex items-center gap-2">
            {onStartTour && (
              <button
                type="button"
                onClick={replayTour}
                className="inline-flex items-center gap-1.5 rounded-lg border border-border-default bg-ink-raised px-2.5 py-1.5 text-[12.5px] font-medium text-cream hover:bg-ink-hover cursor-pointer"
              >
                <Icon name="compass" className="h-3.5 w-3.5 text-cyan" />
                {ui.replayTour}
              </button>
            )}
            <button
              type="button"
              onClick={handlePrint}
              className="inline-flex items-center gap-1.5 rounded-lg border border-border-default bg-ink-raised px-2.5 py-1.5 text-[12.5px] font-medium text-cream-secondary hover:bg-ink-hover hover:text-cream cursor-pointer"
            >
              <Icon name="download" className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">{ui.printGuide}</span>
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label={ui.close}
              title={ui.close}
              className="rounded-lg p-1.5 text-cream-muted hover:bg-ink-hover hover:text-cream cursor-pointer"
            >
              <Icon name="close" className="h-4 w-4" />
            </button>
          </div>
        </header>

        {/* Mobile horizontal section selector */}
        <nav className="print:hidden flex gap-1.5 overflow-x-auto border-b border-border-subtle bg-ink-base/40 px-4 py-2 md:hidden">
          {sections.map((s) => (
            <button
              key={s.id}
              type="button"
              onClick={() => selectSection(s.id)}
              className={`shrink-0 rounded-lg px-2.5 py-1.5 text-[12.5px] font-medium transition-colors ${
                s.id === active.id
                  ? 'bg-ink-raised text-cream shadow-sm ring-1 ring-border-default'
                  : 'text-cream-secondary hover:text-cream'
              }`}
            >
              {pickLang(s.title, lang)}
            </button>
          ))}
        </nav>

        {/* Main 2-column body (screen) */}
        <div className="print:hidden flex min-h-0 flex-1">
          <aside className="hidden w-64 shrink-0 flex-col border-r border-border-subtle bg-ink-base/40 p-3 md:flex">
            <nav className="space-y-1 overflow-y-auto">
              {sections.map((s) => {
                const selected = s.id === active.id;
                return (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => selectSection(s.id)}
                    className={`flex w-full items-center gap-2.5 rounded-xl px-3 py-2.5 text-left text-[13px] transition-colors cursor-pointer ${
                      selected
                        ? 'bg-ink-raised font-medium text-cream shadow-sm ring-1 ring-border-subtle'
                        : 'text-cream-secondary hover:bg-ink-hover hover:text-cream'
                    }`}
                  >
                    <Icon name={s.icon} className={`h-4 w-4 shrink-0 ${selected ? 'text-cyan' : 'text-cream-muted'}`} />
                    <span className="line-clamp-2 leading-snug">{pickLang(s.title, lang)}</span>
                  </button>
                );
              })}
            </nav>
          </aside>

          <main ref={mainRef} className="flex-1 overflow-y-auto px-5 py-5 sm:px-7 sm:py-6">
            {active && <SectionBody section={active} lang={lang} ui={ui} onZoom={(payload) => { setZoomHoverIdx(null); setZoomed(payload); }} />}

            {/* Prev / Next section footer */}
            {(prevSection || nextSection) && (
              <footer className="mt-7 flex items-center justify-between gap-3 border-t border-border-subtle pt-4">
                {prevSection ? (
                  <button
                    type="button"
                    onClick={() => selectSection(prevSection.id)}
                    className="inline-flex max-w-[48%] items-center gap-2 rounded-xl border border-border-subtle bg-ink-base/60 px-3.5 py-2 text-left text-[13px] text-cream-secondary hover:bg-ink-hover hover:text-cream cursor-pointer"
                  >
                    <Icon name="chevronLeft" className="h-4 w-4 shrink-0" />
                    <span className="truncate">{pickLang(prevSection.title, lang)}</span>
                  </button>
                ) : <span />}
                {nextSection && (
                  <button
                    type="button"
                    onClick={() => selectSection(nextSection.id)}
                    className="inline-flex max-w-[48%] items-center gap-2 rounded-xl border border-border-subtle bg-ink-raised px-3.5 py-2 text-right text-[13px] font-medium text-cream hover:bg-ink-hover cursor-pointer"
                  >
                    <span className="truncate">{pickLang(nextSection.title, lang)}</span>
                    <Icon name="chevronRight" className="h-4 w-4 shrink-0 text-cyan" />
                  </button>
                )}
              </footer>
            )}
          </main>
        </div>

        {/* Hidden full-guide DOM cloned by lib/exportFile.printElement() for PDF export */}
        <div className="hidden">
          <div ref={printRef} className="space-y-8 p-6 text-cream">
            <div className="border-b border-border-default pb-4">
              <h1 className="text-[22px] font-bold text-cream">{title}</h1>
              <p className="mt-1 text-[13.5px] text-cream-secondary">{subtitle}</p>
            </div>
            {sections.map((s) => (
              <div key={s.id} className="border-b border-border-subtle pb-6 last:border-0">
                <SectionBody section={s} lang={lang} ui={ui} />
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Lightbox for full-size screenshot inspection with callout pins & legend */}
      {zoomed && (
        <div
          className="print:hidden fixed inset-0 z-[60] flex flex-col items-center justify-center bg-black/85 p-4 backdrop-blur-sm"
          onMouseDown={() => setZoomed(null)}
        >
          <button
            type="button"
            onClick={() => setZoomed(null)}
            aria-label={ui.close}
            title={ui.close}
            className="absolute right-4 top-4 rounded-full bg-white/15 p-2 text-white hover:bg-white/25 cursor-pointer"
          >
            <Icon name="close" className="h-5 w-5" />
          </button>

          <div
            className="flex max-h-[92vh] max-w-[94vw] flex-col items-center overflow-y-auto"
            onMouseDown={(e) => e.stopPropagation()}
          >
            <div className="relative inline-block overflow-hidden rounded-xl border border-white/20 bg-white shadow-2xl">
              <img
                src={zoomed.src}
                alt={zoomed.caption}
                className="block max-h-[72vh] w-auto max-w-[92vw]"
              />
              <CalloutOverlay callouts={zoomed.callouts} hoveredIdx={zoomHoverIdx} onHover={setZoomHoverIdx} />
            </div>

            {zoomed.callouts?.length > 0 && (
              <div className="mt-3 w-full max-w-4xl rounded-xl border border-white/15 bg-black/60 backdrop-blur-sm">
                <CalloutLegend callouts={zoomed.callouts} lang={lang} hoveredIdx={zoomHoverIdx} onHover={setZoomHoverIdx} darkSurface />
              </div>
            )}

            {zoomed.caption && (
              <p className="mt-2.5 max-w-3xl text-center text-[13px] text-white/90">{zoomed.caption}</p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
