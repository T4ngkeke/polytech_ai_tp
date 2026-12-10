/**
 * teacher/SettingsPanels.jsx — "Settings" tabs of a lab and of a class.
 */
import { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import api from '../../lib/api';
import ExamFiles from '../../components/ExamFiles';
import Icon from '../../components/Icon';
import { useT } from '../../lib/i18n';
import { Switch } from '../student/ui';
import { ClassFeatures, FEATURES, LabFeatures } from './Features';

export function LabSettingsPanel({ lab, onToggle, examMode, onLabChange }) {
  const t = useT();
  return (
    <div className="max-w-2xl space-y-4">
      <h3 className="text-[15px] font-semibold text-cream">{t('t.lab.settings')}</h3>
      <div className="flex items-center justify-between gap-3 rounded-2xl border border-border-subtle bg-ink-raised p-5">
        <div className="min-w-0">
          <p className="text-[14px] font-medium text-cream">{t('t.lab.status')}</p>
          <p className="text-[13px] text-cream-muted">{lab.is_active ? t('t.lab.open') : t('t.lab.locked')}</p>
        </div>
        <button onClick={onToggle}
          className={`shrink-0 rounded-lg px-3.5 py-1.5 text-[13px] cursor-pointer hover:bg-ink-hover ${lab.is_active ? 'text-danger' : 'text-cream'}`}>
          <span className="inline-flex items-center gap-1.5">
            <Icon name={lab.is_active ? 'lock' : 'unlock'} className="w-3.5 h-3.5" />
            {lab.is_active ? t('t.lock') : t('t.unlock')}
          </span>
        </button>
      </div>
      <LabFeatures lab={lab} examMode={examMode} onLabChange={onLabChange} />
    </div>
  );
}

function ExamTools({ cls, onChange }) {
  const t = useT();
  const [busy, setBusy] = useState(false);
  const examFeatures = cls.exam_features || {};
  const enabledCount = FEATURES.filter((k) => !!examFeatures[k]).length;

  const toggle = async (key) => {
    setBusy(true);
    try {
      onChange(await api.put(`/api/teacher/classes/${cls.id}/exam-features`, { [key]: !examFeatures[key] }));
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mt-4 border-t border-border-subtle pt-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-[14px] font-medium text-cream">{t('t.exam.toolsTitle')}</p>
        <span className={`text-[13px] ${enabledCount ? 'text-gold' : 'text-cream-muted'}`}>
          {enabledCount ? t('t.exam.toolsN', { n: enabledCount }) : t('t.exam.toolsNone')}
        </span>
      </div>
      <p className="mt-1 text-[13px] text-cream-muted">{t('t.exam.toolsHelp')}</p>
      <div className="mt-3 flex flex-wrap gap-2">
        {FEATURES.map((key) => {
          const on = !!examFeatures[key];
          return (
            <button
              key={key}
              type="button"
              disabled={busy}
              aria-pressed={on}
              title={t(`feat.${key}.help`)}
              onClick={() => toggle(key)}
              className={`inline-flex cursor-pointer items-center gap-1.5 rounded-full border px-3 py-1.5 text-[13px] transition-colors disabled:opacity-50 ${
                on
                  ? 'border-ink bg-ink font-medium text-on-ink'
                  : 'border-border-default bg-ink-base/60 text-cream-secondary hover:bg-ink-hover hover:text-cream'
              }`}
            >
              <Icon name={on ? 'check' : 'plus'} className="h-3.5 w-3.5 shrink-0" />
              <span>{t(`feat.short.${key}`)}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}

export function ClassSettingsPanel({ cls, onChange, onLabChange }) {
  const t = useT();
  const [saving, setSaving] = useState(false);
  const [prepOpen, setPrepOpen] = useState(false);
  const [fileSummary, setFileSummary] = useState({ openCount: 0, totalCount: 0 });

  useEffect(() => {
    setPrepOpen(false);
    setFileSummary({ openCount: 0, totalCount: 0 });
  }, [cls.id]);

  const handleFileSummary = useCallback((next) => setFileSummary(next), []);

  const toggle = async () => {
    setSaving(true);
    try {
      onChange(await api.put(`/api/teacher/classes/${cls.id}/exam-mode`, { exam_mode: !cls.exam_mode }));
      toast.success(t(cls.exam_mode ? 't.exam.toastOff' : 't.exam.toastOn'));
    } catch (err) {
      toast.error(err.message);
    } finally {
      setSaving(false);
    }
  };

  const examTools = cls.exam_features || {};
  const enabledToolsCount = FEATURES.filter((k) => !!examTools[k]).length;
  const hasExamConfig = fileSummary.openCount > 0 || enabledToolsCount > 0;
  const expanded = !!cls.exam_mode || prepOpen;

  return (
    <div className="max-w-3xl space-y-4">
      <section className="rounded-2xl border border-border-subtle bg-ink-raised p-5">
        <h3 className="mb-4 text-[15px] font-semibold text-cream">{t('t.class.settings')}</h3>
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <p className="text-[14px] font-medium text-cream">{t('t.exam.title')}</p>
            <p className="mt-1 text-[13px] text-cream-muted">
              {t(cls.exam_mode ? 't.exam.on' : 't.exam.off')}
            </p>
          </div>
          <Switch checked={!!cls.exam_mode} onChange={toggle} disabled={saving} label={t('t.exam.title')} />
        </div>

        {!cls.exam_mode && (
          <button
            type="button"
            aria-expanded={prepOpen}
            onClick={() => setPrepOpen((v) => !v)}
            className="mt-4 flex w-full cursor-pointer items-center justify-between gap-3 rounded-xl border border-border-subtle bg-ink-base/50 px-3.5 py-2.5 text-left hover:bg-ink-hover transition-colors"
          >
            <span className="flex items-center gap-2 text-[13.5px] font-medium text-cream">
              <Icon name={prepOpen ? 'chevronDown' : 'chevronRight'} className="h-4 w-4 shrink-0 text-cream-muted" />
              <span>{t('t.exam.prepare')}</span>
            </span>
            <span className={`shrink-0 text-[12.5px] ${hasExamConfig ? 'text-gold' : 'text-cream-muted'}`}>
              {hasExamConfig
                ? t('t.exam.summary', { files: fileSummary.openCount, tools: enabledToolsCount })
                : t('t.exam.summaryAllOff')}
            </span>
          </button>
        )}

        <div className={expanded ? '' : 'hidden'}>
          <ExamTools cls={cls} onChange={onChange} />
          <ExamFiles classId={cls.id} examMode={!!cls.exam_mode} onSummaryChange={handleFileSummary} />
        </div>
      </section>
      <ClassFeatures cls={cls} labs={cls.labs || []} onClassChange={onChange} onLabChange={onLabChange} />
    </div>
  );
}
