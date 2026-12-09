/**
 * GuideVisuals.jsx — theme-aware, trilingual UI schematics and zoomable real
 * screenshots embedded inside HelpCenterModal.
 *
 * Schematics render with the app's own CSS tokens (ink-*, cream-*, cyan, gold)
 * so they always match light/dark mode and switch immediately between fr/en/zh.
 */
import { useState } from 'react';
import Icon from '../Icon';
import { pickLang } from './guideContent';

/* ── Reusable visual frame ── */

function VisualFrame({ badge, title, children }) {
  return (
    <div className="my-4 rounded-2xl border border-border-subtle bg-ink-base/70 p-4">
      {(badge || title) && (
        <div className="mb-3 flex items-center gap-2 text-[12px] font-medium text-cream-muted">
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
    { ok: false, label: { fr: 'Recherche web & envoi de fichiers', en: 'Web search & file uploads', zh: '联网搜索 & 上传附件' }, status: { fr: 'Bloqué', en: 'Blocked', zh: '强制关闭' } },
    { ok: false, label: { fr: 'Cours non cochés (même anciennes citations)', en: 'Unchecked course PDFs (even old links)', zh: '未勾选课件（含历史引用）' }, status: { fr: 'Inaccessible', en: 'Blocked', zh: '禁止打开' } },
    { ok: true, label: { fr: 'Fichiers cochés dans la liste d’examen', en: 'Whitelisted exam files', zh: '已勾选的白名单课件' }, status: { fr: 'Autorisé', en: 'Allowed', zh: '允许查阅' } },
    { ok: true, label: { fr: 'Bandeau « Mode examen » + journal d’audit', en: 'Visible Exam banner + full audit log', zh: '考试横幅提示 + 全程审计记录' }, status: { fr: 'Actif', en: 'Active', zh: '自动开启' } },
  ];
  return (
    <VisualFrame
      badge="Exam"
      title={pickLang({ fr: 'Effet immédiat du Mode examen sur toute la classe', en: 'Immediate effect of Exam Mode across the class', zh: '开启考试模式后的权限矩阵' }, lang)}
    >
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        {items.map((it, i) => (
          <div key={i} className="flex items-center justify-between gap-2 rounded-xl border border-border-subtle bg-ink-raised px-3 py-2.5">
            <span className="flex items-center gap-2 text-[12.5px] text-cream">
              <Icon name={it.ok ? 'check' : 'lock'} className={`h-4 w-4 shrink-0 ${it.ok ? 'text-cyan' : 'text-cream-muted'}`} />
              {pickLang(it.label, lang)}
            </span>
            <span className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-medium ${it.ok ? 'bg-cyan/15 text-cyan' : 'bg-ink-surface text-cream-muted'}`}>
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
      badge="p.23"
      title={pickLang({ fr: 'Survol = aperçu instantané · Clic = PDF original surligné', en: 'Hover = instant preview · Click = highlighted PDF side panel', zh: '悬停看原文摘录 · 点击右侧分屏高亮原页' }, lang)}
    >
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div className="rounded-xl border border-border-subtle bg-ink-raised p-3.5">
          <div className="text-[11px] font-medium uppercase tracking-wide text-cream-muted">
            {pickLang({ fr: 'Dans la réponse', en: 'Inside the answer', zh: '回答正文里' }, lang)}
          </div>
          <p className="mt-2 text-[13px] leading-relaxed text-cream">
            {pickLang({
              fr: 'Le torseur de cohésion représente les efforts intérieurs sur la coupure ',
              en: 'The cohesion torsor represents the internal forces across the section ',
              zh: '内力旋量表示假想截面上两侧的相互作用内力 ',
            }, lang)}
            <span className="inline-flex items-center rounded-md bg-cyan/15 px-1.5 py-0.5 font-mono text-[11.5px] font-semibold text-cyan">
              p.23
            </span>
            .
          </p>
          <div className="mt-2.5 rounded-lg border border-cyan/30 bg-ink-base p-2.5 text-[12px] text-cream-secondary">
            <div className="flex items-center justify-between text-[11px] font-medium text-cream">
              <span>MECA511_CM1.pdf</span>
              <span className="text-cyan">p.23</span>
            </div>
            <div className="mt-1 italic text-cream-muted">
              {pickLang({
                fr: '« Le torseur de cohésion en G lorsque l’on étudie (E₁) est noté {T_coh}… »',
                en: '"The cohesion torsor at G when studying (E₁) is written {T_coh}…"',
                zh: '「研究 (E₁) 时在 G 点的内力旋量记为 {T_coh}……」',
              }, lang)}
            </div>
          </div>
        </div>

        <div className="flex flex-col justify-between rounded-xl border border-border-subtle bg-ink-raised p-3.5">
          <div>
            <div className="text-[11px] font-medium uppercase tracking-wide text-cream-muted">
              {pickLang({ fr: 'Comment distinguer les sources ?', en: 'How to read source boundaries', zh: '如何分辨出处边界？' }, lang)}
            </div>
            <div className="mt-2.5 space-y-2 text-[12.5px]">
              <div className="flex items-start gap-2">
                <span className="mt-0.5 shrink-0 rounded bg-cyan/15 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-cyan">p.23</span>
                <span className="text-cream">
                  {pickLang({ fr: 'Passage lu et vérifié dans votre cours PDF.', en: 'Verified passage read directly from your course PDF.', zh: '直接出自助教已读取的课程 PDF 原页。' }, lang)}
                </span>
              </div>
              <div className="flex items-start gap-2">
                <span className="mt-0.5 shrink-0 rounded bg-ink-surface px-1.5 py-0.5 font-mono text-[11px] text-cream-secondary">[W1]</span>
                <span className="text-cream-secondary">
                  {pickLang({ fr: 'Source web externe (si recherche web activée).', en: 'External web source (when web search is enabled).', zh: '来自外部联网搜索结果（仅联网开启时）。' }, lang)}
                </span>
              </div>
              <div className="flex items-start gap-2">
                <span className="mt-0.5 shrink-0 rounded border border-dashed border-border-default px-1.5 py-0.5 text-[11px] text-cream-muted">—</span>
                <span className="text-cream-muted">
                  {pickLang({ fr: 'Sans pastille : explication générale à vérifier.', en: 'No badge: general explanation — double-check with slides.', zh: '无页码标记：模型通用解释，建议对照课件核实。' }, lang)}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </VisualFrame>
  );
}

function StudentToolsVisual({ lang }) {
  const tools = [
    { icon: 'deep', name: { fr: 'Réflexion approfondie', en: 'Deep thinking', zh: '深度思考' }, when: { fr: 'Exercices longs ou croisant plusieurs PDF', en: 'Multi-step or cross-document exercises', zh: '跨多份讲义的综合大题与推导' } },
    { icon: 'globe', name: { fr: 'Recherche web', en: 'Web search', zh: '联网搜索' }, when: { fr: 'Docs de librairies, erreurs hors cours', en: 'External library docs & compiler errors', zh: '查外部库文档与课件外报错' } },
    { icon: 'terminal', name: { fr: 'Python (navigateur)', en: 'Browser Python', zh: '浏览器 Python' }, when: { fr: 'Tester du code localement en 1 clic', en: 'Run snippets in-browser in 1 click', zh: '原地运行代码块验证输出' } },
    { icon: 'paperclip', name: { fr: 'Fichiers & images', en: 'Files & images', zh: '上传代码/截图' }, when: { fr: 'Glisser-déposer code, PDF ou capture', en: 'Drag & drop code, PDF, or screenshots', zh: '拖入代码文件、PDF 或题目截图' } },
  ];
  return (
    <VisualFrame
      badge="+"
      title={pickLang({ fr: 'Quand utiliser chaque option du menu « + » ?', en: 'When to use each option in the "+" menu', zh: '「+」菜单 4 项功能速查' }, lang)}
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
    { icon: 'sparkles', label: { fr: 'Mémoire personnelle', en: 'Personal memory', zh: '个人记忆开关' }, desc: { fr: 'Paramètres › Personnel', en: 'Settings › Personal', zh: '设置 → 个人，可随时开关' } },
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

/** Real UI screenshot card with click-to-zoom lightbox and graceful error fallback. */
export function GuideScreenshot({ screenshot, lang, zoomHint, onZoom }) {
  const [failed, setFailed] = useState(false);
  if (!screenshot?.src || failed) return null;
  const caption = pickLang(screenshot.caption, lang);
  return (
    <figure className="my-4 overflow-hidden rounded-2xl border border-border-subtle bg-ink-raised">
      <button
        type="button"
        onClick={() => onZoom?.({ src: screenshot.src, caption })}
        title={zoomHint}
        className="group relative block w-full cursor-zoom-in overflow-hidden bg-ink-base text-left"
      >
        <img
          src={screenshot.src}
          alt={caption}
          loading="lazy"
          onError={() => setFailed(true)}
          className="w-full max-h-[360px] object-cover object-top transition-transform duration-200 group-hover:scale-[1.01]"
        />
        <span className="print:hidden pointer-events-none absolute right-3 bottom-3 inline-flex items-center gap-1 rounded-full bg-black/65 px-2.5 py-1 text-[11.5px] text-white opacity-90 backdrop-blur-sm">
          <Icon name="search" className="h-3.5 w-3.5" />
          {zoomHint}
        </span>
      </button>
      {caption && (
        <figcaption className="border-t border-border-subtle px-3.5 py-2 text-[12px] text-cream-secondary">
          {caption}
        </figcaption>
      )}
    </figure>
  );
}
