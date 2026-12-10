/**
 * GuideVisuals.jsx — theme-aware, trilingual UI schematics and zoomable real
 * screenshots with numbered interactive callout pins for HelpCenterModal.
 *
 * Schematics render with the app's own CSS tokens (ink-*, cream-*, cyan, gold)
 * so they match both light and dark themes and switch cleanly between fr/en/zh.
 */
import { useState } from 'react';
import Icon from '../Icon';
import { pickLang } from './guideContent';

/* ── Reusable visual frame ── */

function VisualFrame({ badge, title, children }) {
  return (
    <div className="my-3.5 rounded-2xl border border-border-subtle bg-ink-base/70 p-3.5 sm:p-4">
      {(badge || title) && (
        <div className="mb-2.5 flex items-center gap-2 text-[12px] font-medium text-cream-muted">
          {badge && (
            <span className="rounded-md bg-ink-surface px-1.5 py-0.5 text-[11px] font-semibold text-cyan">
              {badge}
            </span>
          )}
          {title && <span>{title}</span>}
        </div>
      )}
      {children}
    </div>
  );
}

/* ── Teacher schematics ── */

function DocPipelineVisual({ lang }) {
  const steps = [
    { icon: 'upload', state: 'pending', label: { fr: 'Dépôt PDF', en: 'Upload PDF', zh: '上传 PDF' }, sub: { fr: 'Classe ou TP', en: 'Class or Lab', zh: '班级或 TP 范围' } },
    { icon: 'chip', state: 'processing', label: { fr: 'Analyse MinerU', en: 'MinerU parse', zh: 'MinerU 解析' }, sub: { fr: 'Texte, LaTeX, figures', en: 'Text, LaTeX, figures', zh: '正文、公式、图表' } },
    { icon: 'pencil', state: 'optional', label: { fr: 'Révision (option)', en: 'Review (optional)', zh: '块级校对（可选）' }, sub: { fr: 'Corriger un bloc', en: 'Fix any block', zh: '定点修正公式/图注' } },
    { icon: 'check', state: 'ready', label: { fr: 'Publié & cité', en: 'Published & cited', zh: '发布并可引用' }, sub: { fr: 'Pastilles p.xx', en: 'p.xx citations', zh: '学生端 p.xx 溯源' } },
  ];
  return (
    <VisualFrame
      badge="PDF"
      title={pickLang({ fr: 'Cycle de vie d’un document de cours', en: 'Course document lifecycle', zh: '课件入库与发布流程' }, lang)}
    >
      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
        {steps.map((s, idx) => (
          <div key={s.state} className="relative flex flex-col gap-1.5 rounded-xl border border-border-subtle bg-ink-raised p-3">
            <div className="flex items-center justify-between">
              <span className={`inline-flex h-7 w-7 items-center justify-center rounded-lg ${idx === 3 ? 'bg-cyan/15 text-cyan' : 'bg-ink-surface text-cream-secondary'}`}>
                <Icon name={s.icon} className="h-4 w-4" />
              </span>
              <span className="text-[11px] font-mono text-cream-muted">{idx + 1}/4</span>
            </div>
            <div className="text-[13px] font-medium text-cream">{pickLang(s.label, lang)}</div>
            <div className="text-[11.5px] leading-snug text-cream-muted">{pickLang(s.sub, lang)}</div>
          </div>
        ))}
      </div>
    </VisualFrame>
  );
}

function RuleInheritanceVisual({ lang }) {
  const layers = [
    {
      level: { fr: 'Niveau 1 · Classe', en: 'Level 1 · Class', zh: '第 1 层 · 班级（全课默认）' },
      rule: { fr: '« Guide par étapes sans donner la solution complète. »', en: '"Guide step by step without giving the full solution."', zh: '「分步骤引导，不直接给出完整答案。」' },
      tag: { fr: 'Hérité par tous les TP', en: 'Inherited by every lab', zh: '所有 TP 自动继承' },
    },
    {
      level: { fr: 'Niveau 2 · TP', en: 'Level 2 · Lab', zh: '第 2 层 · TP（单次实验叠加）' },
      rule: { fr: '« Rappelle la convention de signe du CM1 avant le calcul. »', en: '"Remind students of the CM1 sign convention first."', zh: '「计算前先提醒核对 CM1 里的符号约定。」' },
      tag: { fr: 'Spécifique à cette séance', en: 'Specific to this lab', zh: '仅对当前 TP 生效' },
    },
    {
      level: { fr: 'Niveau 3 · Étudiant (optionnel)', en: 'Level 3 · Student (optional)', zh: '第 3 层 · 单个学生（可选）' },
      rule: { fr: '« Propose un exemple simple avant de généraliser. »', en: '"Give one concrete example before generalizing."', zh: '「先给一个简单例子再做抽象推导。」' },
      tag: { fr: 'Suivi individuel', en: 'Individual coaching', zh: '个别化辅导' },
    },
  ];
  return (
    <VisualFrame
      badge="3×"
      title={pickLang({ fr: 'Empilement automatique des règles + détection de conflits', en: 'Automatic rule stacking + conflict detection', zh: '三层规则自动合并 + 冲突检测' }, lang)}
    >
      <div className="space-y-2">
        {layers.map((l, i) => (
          <div key={i} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border-subtle bg-ink-raised px-3.5 py-2.5">
            <div className="min-w-0">
              <div className="text-[11.5px] font-semibold text-cyan">{pickLang(l.level, lang)}</div>
              <div className="mt-0.5 text-[13px] text-cream">{pickLang(l.rule, lang)}</div>
            </div>
            <span className="shrink-0 rounded-full bg-ink-surface px-2.5 py-0.5 text-[11px] text-cream-secondary">
              {pickLang(l.tag, lang)}
            </span>
          </div>
        ))}
      </div>
    </VisualFrame>
  );
}

function PythonSplitVisual({ lang }) {
  return (
    <VisualFrame
      badge="Python"
      title={pickLang({ fr: 'Deux interrupteurs indépendants — ne pas confondre', en: 'Two separate switches — what each one controls', zh: '两个独立 Python 开关的职责对比' }, lang)}
    >
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div className="rounded-xl border border-cyan/35 bg-ink-raised p-3.5">
          <div className="flex items-center gap-2 text-[13px] font-semibold text-cream">
            <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-cyan/15 text-cyan">
              <Icon name="server" className="h-4 w-4" />
            </span>
            {pickLang({ fr: 'Python assistant (serveur)', en: 'Assistant Python (server)', zh: 'AI 服务端 Python' }, lang)}
          </div>
          <p className="mt-2 text-[12.5px] leading-relaxed text-cream-secondary">
            {pickLang({
              fr: 'Exécuté par l’IA dans un bac à sable isolé côté serveur : vérifie un calcul, teste un algorithme et trace des courbes affichées sous la réponse.',
              en: 'Run by the AI inside an isolated server sandbox: verifies numerical answers, tests code, and renders plots below the reply.',
              zh: '由模型在服务端隔离沙箱中自动运行：用于验算数值、验证算法，并直接把 matplotlib 图表显示在回答下方。',
            }, lang)}
          </p>
          <div className="mt-2.5 text-[11.5px] font-medium text-cyan">
            {pickLang({ fr: 'Contrôlé uniquement par l’enseignant', en: 'Controlled by the teacher only', zh: '仅由老师控制，学生无权改' }, lang)}
          </div>
        </div>

        <div className="rounded-xl border border-border-subtle bg-ink-raised p-3.5">
          <div className="flex items-center gap-2 text-[13px] font-semibold text-cream">
            <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-ink-surface text-cream-secondary">
              <Icon name="terminal" className="h-4 w-4" />
            </span>
            {pickLang({ fr: 'Python navigateur (étudiant)', en: 'Browser Python (student)', zh: '学生浏览器 Python' }, lang)}
          </div>
          <p className="mt-2 text-[12.5px] leading-relaxed text-cream-secondary">
            {pickLang({
              fr: 'Autorise l’étudiant à activer le bouton « Exécuter » sur les blocs de code pour lancer du Python localement dans son navigateur (Pyodide).',
              en: 'Lets students toggle the local Run button on code blocks to execute Python right in their browser (Pyodide).',
              zh: '允许学生在自己浏览器里开关本地运行权限（Pyodide），点击代码块即可原地试跑代码。',
            }, lang)}
          </p>
          <div className="mt-2.5 text-[11.5px] font-medium text-cream-muted">
            {pickLang({ fr: 'Le seul bouton Python visible côté étudiant', en: 'The only Python switch shown to students', zh: '学生端唯一可见的 Python 开关' }, lang)}
          </div>
        </div>
      </div>
    </VisualFrame>
  );
}

function ExamModeVisual({ lang }) {
  const items = [
    { ok: 'opt', label: { fr: 'Outils (Web, Python, Envois, Approfondie)', en: 'Tools (Web, Python, Uploads, Deep)', zh: '工具开关（联网 / Python / 上传 / 深度）' }, status: { fr: 'Fermés par défaut (au choix)', en: 'Off by default (toggle any)', zh: '默认全关，可逐项按需放行' } },
    { ok: false, label: { fr: 'Cours non cochés & anciens fils', en: 'Unchecked PDFs & prior chats', zh: '未勾选课件 & 考前旧对话' }, status: { fr: 'Masqué / Fermé', en: 'Hidden / Closed', zh: '隐藏 / 禁看' } },
    { ok: true, label: { fr: 'Fichiers cochés dans la liste d’examen', en: 'Whitelisted exam files', zh: '已勾选的白名单课件' }, status: { fr: 'Autorisé', en: 'Allowed', zh: '允许查阅' } },
    { ok: true, label: { fr: 'Bandeau « Mode examen » + journal d’audit', en: 'Visible Exam banner + full audit log', zh: '考试横幅提示 + 全程审计记录' }, status: { fr: 'Actif', en: 'Active', zh: '自动开启' } },
  ];
  return (
    <VisualFrame
      badge="Exam"
      title={pickLang({ fr: 'Effet du Mode examen : isolation stricte + outils configurables', en: 'Exam Mode effect: strict isolation + configurable tools', zh: '考试模式效果：考场严格隔离 + 工具按需放行' }, lang)}
    >
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        {items.map((it, i) => (
          <div key={i} className="flex items-center justify-between gap-2 rounded-xl border border-border-subtle bg-ink-raised px-3 py-2.5">
            <span className="flex items-center gap-2 text-[12.5px] text-cream">
              <Icon
                name={it.ok === true ? 'check' : it.ok === 'opt' ? 'settings' : 'lock'}
                className={`h-4 w-4 shrink-0 ${it.ok === true ? 'text-cyan' : it.ok === 'opt' ? 'text-gold' : 'text-cream-muted'}`}
              />
              {pickLang(it.label, lang)}
            </span>
            <span className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-medium ${
              it.ok === true ? 'bg-cyan/15 text-cyan' : it.ok === 'opt' ? 'bg-warn-soft text-gold' : 'bg-ink-surface text-cream-muted'
            }`}>
              {pickLang(it.status, lang)}
            </span>
          </div>
        ))}
      </div>
    </VisualFrame>
  );
}

function TeacherLoopVisual({ lang }) {
  const nodes = [
    { icon: 'settings', label: { fr: '1. Configurer', en: '1. Configure', zh: '1. 配置课件与规则' } },
    { icon: 'play', label: { fr: '2. Tester (Essai)', en: '2. Test drive', zh: '2. 进 Essai 试运行' } },
    { icon: 'users', label: { fr: '3. Séance TP', en: '3. Run lab', zh: '3. 学生上课使用' } },
    { icon: 'pulse', label: { fr: '4. Analyse & Audit', en: '4. Analytics & Audit', zh: '4. 复盘学情与配额' } },
  ];
  return (
    <VisualFrame
      badge="Flow"
      title={pickLang({ fr: 'Routine recommandée avant et après un TP', en: 'Recommended workflow before and after a lab', zh: '开课前后推荐工作流' }, lang)}
    >
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {nodes.map((n, i) => (
          <div key={i} className="flex items-center gap-2 rounded-xl border border-border-subtle bg-ink-raised px-3 py-2.5">
            <Icon name={n.icon} className="h-4 w-4 shrink-0 text-cyan" />
            <span className="text-[12.5px] font-medium text-cream">{pickLang(n.label, lang)}</span>
          </div>
        ))}
      </div>
    </VisualFrame>
  );
}

/* ── Student schematics ── */

function CitationHoverVisual({ lang }) {
  return (
    <VisualFrame
      badge="p.xx"
      title={pickLang({ fr: 'Comment distinguer les sources dans une réponse ?', en: 'How to read source badges inside an answer', zh: '如何分辨回答中的出处标记？' }, lang)}
    >
      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
        <div className="flex items-start gap-2 rounded-xl border border-border-subtle bg-ink-raised p-3 text-[12.5px]">
          <span className="mt-0.5 shrink-0 rounded bg-cyan/15 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-cyan">p.15</span>
          <span className="text-cream">
            {pickLang({ fr: 'Passage vérifié dans votre PDF (survol + clic).', en: 'Verified slide from your PDF (hover + click).', zh: '出自已核实课件原页（可悬停与点击分屏）。' }, lang)}
          </span>
        </div>
        <div className="flex items-start gap-2 rounded-xl border border-border-subtle bg-ink-raised p-3 text-[12.5px]">
          <span className="mt-0.5 shrink-0 rounded bg-ink-surface px-1.5 py-0.5 font-mono text-[11px] text-cream-secondary">[W1]</span>
          <span className="text-cream-secondary">
            {pickLang({ fr: 'Source web externe (si recherche web autorisée).', en: 'External web source (when web search is enabled).', zh: '外部联网检索来源（仅联网开启时）。' }, lang)}
          </span>
        </div>
        <div className="flex items-start gap-2 rounded-xl border border-border-subtle bg-ink-raised p-3 text-[12.5px]">
          <span className="mt-0.5 shrink-0 rounded border border-dashed border-border-default px-1.5 py-0.5 text-[11px] text-cream-muted">—</span>
          <span className="text-cream-muted">
            {pickLang({ fr: 'Sans pastille : rappel général hors document.', en: 'No badge: general background explanation.', zh: '无页码标记：通用背景解释，可对照课件核实。' }, lang)}
          </span>
        </div>
      </div>
    </VisualFrame>
  );
}

function StudentToolsVisual({ lang }) {
  const tools = [
    { icon: 'paperclip', name: { fr: 'Fichiers & captures', en: 'Files & screenshots', zh: '上传代码/截图' }, when: { fr: 'Glisser-déposer code, PDF ou photo d’énoncé', en: 'Drag & drop code, PDFs, or exercise photos', zh: '直接拖入代码、PDF 或题目截图' } },
    { icon: 'globe', name: { fr: 'Recherche web', en: 'Web search', zh: '联网搜索' }, when: { fr: 'Docs de librairies, erreurs hors du cours', en: 'External API docs & compiler errors', zh: '查外部库文档与课件外报错' } },
    { icon: 'terminal', name: { fr: 'Python (navigateur)', en: 'Browser Python', zh: '浏览器 Python' }, when: { fr: 'Tester du code localement en 1 clic', en: 'Run snippets in-browser in 1 click', zh: '原地运行代码块验证输出' } },
    { icon: 'deep', name: { fr: 'Recherche approfondie', en: 'Deep research', zh: '深度研究' }, when: { fr: 'Problèmes longs ou multi-documents', en: 'Complex or cross-document exercises', zh: '跨多份讲义的综合大题与推导' } },
  ];
  return (
    <VisualFrame
      badge="+"
      title={pickLang({ fr: 'Quand activer chaque option du menu « + » ?', en: 'When to use each option in the "+" menu', zh: '「+」菜单 4 项功能速查' }, lang)}
    >
      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
        {tools.map((tool, i) => (
          <div key={i} className="flex items-start gap-2.5 rounded-xl border border-border-subtle bg-ink-raised p-3">
            <span className="mt-0.5 inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-ink-surface text-cyan">
              <Icon name={tool.icon} className="h-4 w-4" />
            </span>
            <div className="min-w-0">
              <div className="text-[13px] font-medium text-cream">{pickLang(tool.name, lang)}</div>
              <div className="mt-0.5 text-[12px] text-cream-muted">{pickLang(tool.when, lang)}</div>
            </div>
          </div>
        ))}
      </div>
    </VisualFrame>
  );
}

function SessionControlsVisual({ lang }) {
  const items = [
    { icon: 'stop', label: { fr: 'Stop immédiat', en: 'Instant stop', zh: '随时停止生成' }, desc: { fr: 'Interrompt sans bloquer la suite', en: 'Stops cleanly without locking chat', zh: '秒停且不阻塞下一次追问' } },
    { icon: 'pencil', label: { fr: 'Versions ‹ 1/2 ›', en: 'Versions ‹ 1/2 ›', zh: '多版本切换 ‹ 1/2 ›' }, desc: { fr: 'Modifier et comparer les réponses', en: 'Edit & compare previous replies', zh: '修改重问并保留旧版对比' } },
    { icon: 'sparkles', label: { fr: 'Mémoire personnelle', en: 'Personal memory', zh: '个人记忆开关' }, desc: { fr: 'Paramètres › Personnalisation', en: 'Settings › Personal', zh: '设置 → 个性化，可随时开关' } },
    { icon: 'pulse', label: { fr: 'Demande de quota', en: 'Quota refill request', zh: '一键申请配额' }, desc: { fr: 'Notification directe à l’enseignant', en: 'Sent straight to your teacher', zh: '配额满时直接通知任课老师' } },
  ];
  return (
    <VisualFrame
      badge="Ctrl"
      title={pickLang({ fr: 'Raccourcis utiles pendant une séance', en: 'Handy controls during a session', zh: '常用对话与配额控制' }, lang)}
    >
      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
        {items.map((it, i) => (
          <div key={i} className="flex items-start gap-2.5 rounded-xl border border-border-subtle bg-ink-raised p-3">
            <Icon name={it.icon} className="mt-0.5 h-4 w-4 shrink-0 text-cream-secondary" />
            <div className="min-w-0">
              <div className="text-[13px] font-medium text-cream">{pickLang(it.label, lang)}</div>
              <div className="mt-0.5 text-[12px] text-cream-muted">{pickLang(it.desc, lang)}</div>
            </div>
          </div>
        ))}
      </div>
    </VisualFrame>
  );
}

const VISUAL_MAP = {
  docPipeline: DocPipelineVisual,
  ruleInheritance: RuleInheritanceVisual,
  pythonSplit: PythonSplitVisual,
  examMode: ExamModeVisual,
  teacherLoop: TeacherLoopVisual,
  citationHover: CitationHoverVisual,
  studentTools: StudentToolsVisual,
  sessionControls: SessionControlsVisual,
};

export function GuideVisual({ name, lang }) {
  const Comp = VISUAL_MAP[name];
  if (!Comp) return null;
  return <Comp lang={lang} />;
}

/* ── Shared Callout Overlay & Numbered Legend ── */

export function CalloutOverlay({ callouts, hoveredIdx, onHover }) {
  if (!Array.isArray(callouts) || callouts.length === 0) return null;
  return (
    <div className="pointer-events-none absolute inset-0">
      {callouts.map((c, idx) => {
        const active = hoveredIdx === idx;
        return (
          <span
            key={idx}
            onMouseEnter={() => onHover?.(idx)}
            onMouseLeave={() => onHover?.(null)}
            style={{ left: `${c.x}%`, top: `${c.y}%` }}
            className={`pointer-events-auto absolute -translate-x-1/2 -translate-y-1/2 inline-flex h-6 w-6 items-center justify-center rounded-full bg-cyan font-mono text-[12px] font-bold text-white ring-2 ring-white shadow-md transition-transform duration-150 ${
              active ? 'scale-125 ring-[3px] z-20' : 'z-10'
            }`}
          >
            {idx + 1}
          </span>
        );
      })}
    </div>
  );
}

export function CalloutLegend({ callouts, lang, hoveredIdx, onHover, darkSurface = false }) {
  if (!Array.isArray(callouts) || callouts.length === 0) return null;
  return (
    <ol className={`grid grid-cols-1 gap-1.5 px-3.5 py-2.5 sm:grid-cols-2 ${darkSurface ? 'text-white/90' : 'border-t border-border-subtle bg-ink-base/40 text-cream'}`}>
      {callouts.map((c, idx) => {
        const active = hoveredIdx === idx;
        return (
          <li
            key={idx}
            onMouseEnter={() => onHover?.(idx)}
            onMouseLeave={() => onHover?.(null)}
            className={`flex items-start gap-2 rounded-lg px-2 py-1 text-[12px] leading-snug transition-colors ${
              active ? (darkSurface ? 'bg-white/15' : 'bg-ink-hover') : ''
            }`}
          >
            <span className="mt-0.5 inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-cyan font-mono text-[10.5px] font-bold text-white">
              {idx + 1}
            </span>
            <span className={darkSurface ? 'text-white/95' : 'text-cream-secondary'}>{pickLang(c.label, lang)}</span>
          </li>
        );
      })}
    </ol>
  );
}

/** Real uncropped UI screenshot card with numbered callout pins & zoom lightbox. */
export function GuideScreenshot({ screenshot, lang, zoomHint, showMarkersLabel, hideMarkersLabel, onZoom }) {
  const [failed, setFailed] = useState(false);
  const [hoveredIdx, setHoveredIdx] = useState(null);
  const [showPins, setShowPins] = useState(true);

  if (!screenshot?.src || failed) return null;
  const caption = pickLang(screenshot.caption, lang);
  const callouts = Array.isArray(screenshot.callouts) ? screenshot.callouts : [];

  return (
    <figure className="my-3 overflow-hidden rounded-2xl border border-border-subtle bg-ink-raised shadow-sm">
      <div className="relative bg-ink-base">
        <button
          type="button"
          onClick={() => onZoom?.({ src: screenshot.src, caption, callouts })}
          title={zoomHint}
          className="group relative block w-full cursor-zoom-in overflow-hidden text-left"
        >
          <img
            src={screenshot.src}
            alt={caption}
            loading="lazy"
            onError={() => setFailed(true)}
            className="block h-auto w-full transition-transform duration-200 group-hover:scale-[1.005]"
          />
          {showPins && <CalloutOverlay callouts={callouts} hoveredIdx={hoveredIdx} onHover={setHoveredIdx} />}
          {zoomHint && (
            <span className="print:hidden pointer-events-none absolute right-2.5 bottom-2.5 inline-flex items-center gap-1 rounded-full bg-black/70 px-2.5 py-1 text-[11px] font-medium text-white opacity-90 backdrop-blur-sm">
              <Icon name="search" className="h-3 w-3" />
              {zoomHint}
            </span>
          )}
        </button>
      </div>

      {showPins && <CalloutLegend callouts={callouts} lang={lang} hoveredIdx={hoveredIdx} onHover={setHoveredIdx} />}

      {(caption || callouts.length > 0) && (
        <figcaption className="flex flex-wrap items-center justify-between gap-2 border-t border-border-subtle px-3.5 py-2 text-[12px] text-cream-secondary">
          <span className="min-w-0 flex-1">{caption}</span>
          {callouts.length > 0 && showMarkersLabel && (
            <button
              type="button"
              onClick={() => setShowPins((v) => !v)}
              className="print:hidden shrink-0 rounded-md px-2 py-0.5 text-[11px] font-medium text-cream-muted hover:bg-ink-hover hover:text-cream cursor-pointer"
            >
              {showPins ? hideMarkersLabel : showMarkersLabel}
            </button>
          )}
        </figcaption>
      )}
    </figure>
  );
}
