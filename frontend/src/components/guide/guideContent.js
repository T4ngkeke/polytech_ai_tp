/**
 * guideContent.js — trilingual (fr / en / zh) illustrated user guide for
 * teachers and students, shown inside HelpCenterModal.
 *
 * Every string lives in { fr, en, zh } so the guide automatically follows the
 * active UI language (lib/i18n.js). Visual keys map to GuideVisuals.jsx.
 */

export const GUIDE_UI = {
  fr: {
    teacherTitle: 'Guide enseignant',
    teacherSubtitle: 'Configurer vos classes, vos cours, vos règles et vos examens sur Edu-LLM.',
    studentTitle: 'Guide étudiant',
    studentSubtitle: 'Tirer le meilleur parti de l’assistant de cours, des citations et des outils.',
    replayTour: 'Revoir la visite guidée',
    printGuide: 'Imprimer / PDF',
    close: 'Fermer',
    zoomHint: 'Cliquer pour agrandir',
    tipLabel: 'Bon réflexe',
    warningLabel: 'Point d’attention',
    exampleLabel: 'Exemple concret',
    allSectionsPrintNote: 'Guide complet Edu-LLM',
  },
  en: {
    teacherTitle: 'Teacher Guide',
    teacherSubtitle: 'Set up classes, course documents, teaching rules, and exam mode on Edu-LLM.',
    studentTitle: 'Student Guide',
    studentSubtitle: 'Make the most of the course assistant, citations, and built-in tools.',
    replayTour: 'Replay quick tour',
    printGuide: 'Print / PDF',
    close: 'Close',
    zoomHint: 'Click to enlarge',
    tipLabel: 'Good practice',
    warningLabel: 'Watch out',
    exampleLabel: 'Example',
    allSectionsPrintNote: 'Complete Edu-LLM Guide',
  },
  zh: {
    teacherTitle: '教师使用指南',
    teacherSubtitle: '系统掌握班级搭建、课件入库审核、三层教学规则、双 Python 开关与考试模式。',
    studentTitle: '学生使用指南',
    studentSubtitle: '快速上手课程问答、原文页码核对、工具开关与对话配额管理。',
    replayTour: '重播界面引导',
    printGuide: '打印 / 导出 PDF',
    close: '关闭',
    zoomHint: '点击查看大图',
    tipLabel: '实用建议',
    warningLabel: '注意事项',
    exampleLabel: '示例',
    allSectionsPrintNote: 'Edu-LLM 完整使用指南',
  },
};

export const GUIDES = {
  teacher: [
    {
      id: 'setup',
      icon: 'layers',
      title: {
        fr: '1. Classes, TP et invitations',
        en: '1. Classes, labs & invites',
        zh: '1. 班级、TP 与学生邀请',
      },
      summary: {
        fr: 'Structurez votre enseignement en classes (UE / matière) puis en TP ou chapitres.',
        en: 'Organize your course into classes (subjects) and labs (assignments or chapters).',
        zh: '按「班级（课程）→ TP（章节/实验）」两层结构组织教学内容与权限。',
      },
      paragraphs: {
        fr: [
          'Une classe regroupe vos étudiants (via un code d’invitation unique à 6 caractères), vos polycopiés communs et vos réglages par défaut.',
          'Chaque TP (Lab) hérite des réglages et documents de la classe, tout en permettant d’ajouter des énoncés spécifiques, de verrouiller un TP terminé ou d’activer des outils propres à cette séance.',
        ],
        en: [
          'A class holds your students (via a 6-character invite code), shared course files, and default rules/settings.',
          'Each lab inherits everything from its class while letting you attach lab-specific handouts, override tools for that session, or lock the lab once finished.',
        ],
        zh: [
          '一个「班级」对应一门课程，包含 6 位学生邀请码、全课共享讲义、默认教学规则与功能开关。',
          '班级下的每个「TP / Lab」自动继承班级的全部课件与设置，也可以单独补充本次实验讲义、覆写工具开关，或在课后锁定该 TP。',
        ],
      },
      bullets: {
        fr: [
          'Partagez simplement le code d’invitation (onglet Paramètres) au début du semestre : les étudiants rejoignent la classe en autonomie.',
          'Verrouiller un TP met les conversations en lecture seule sans rien supprimer.',
          'Archiver une classe ou un TP la masque de la barre latérale ; vous pouvez la restaurer depuis la section « Archivés ».',
        ],
        en: [
          'Share the 6-character invite code (Settings tab) on day one so students self-enroll.',
          'Locking a lab makes existing chats read-only without deleting student history.',
          'Archiving hides an old class or lab from the sidebar; you can restore it anytime under Archived.',
        ],
        zh: [
          '在「设置」页复制 6 位邀请码发给学生，学生登录后输入即可自主入班。',
          '锁定 TP 后，学生仍可查阅历史对话，但不能继续发新消息。',
          '学期结束后可归档旧班级或 TP，随时可在左侧「已归档」中恢复。',
        ],
      },
      tip: {
        fr: 'Placez les cours magistraux (CM) au niveau de la Classe pour qu’ils soient accessibles partout, et les sujets de TP au niveau de chaque TP.',
        en: 'Upload lecture slides at the Class level so every lab can cite them, and upload assignment sheets inside each Lab.',
        zh: '把全学期通用的讲义（CM）上传到「班级」层级，把单次实验题单传到对应「TP」层级，最省心且不易漏引。',
      },
    },
    {
      id: 'documents',
      icon: 'book',
      title: {
        fr: '2. Cours PDF, analyse et révision',
        en: '2. PDF ingestion & review',
        zh: '2. 课件上传、解析与修订',
      },
      summary: {
        fr: 'Comment vos PDF sont découpés, indexés et vérifiables bloc par bloc avant publication.',
        en: 'How uploaded PDFs are parsed into structured blocks, indexed, and reviewed if needed.',
        zh: '了解 PDF 从上传解析、图注公式校对到学生可检索的完整流水线。',
      },
      visual: 'docPipeline',
      screenshot: {
        src: '/guide/teacher-documents.png',
        caption: {
          fr: 'Onglet Fichiers : suivi en direct de l’analyse PDF, statut d’indexation et accès à l’éditeur de blocs.',
          en: 'Documents tab: live PDF parsing progress, indexing status, and block-level review.',
          zh: '文件管理页：实时查看每个 PDF 的解析进度、可检索状态与块级编辑器入口。',
        },
      },
      paragraphs: {
        fr: [
          'Lorsque vous déposez un PDF, le worker l’analyse page par page (texte, formules LaTeX, tableaux et figures) puis génère automatiquement des descriptions d’images et l’index de recherche.',
          'Si une formule scannée ou un schéma complexe est mal reconnu, cliquez sur le document pour ouvrir l’éditeur structuré : vous pouvez corriger un bloc précis, exclure un en-tête parasite et publier une nouvelle révision.',
        ],
        en: [
          'Uploaded PDFs are parsed page by page (text, LaTeX formulas, tables, and figures), captioned automatically, and indexed for semantic + keyword search.',
          'If a scanned formula or diagram needs a tweak, click the document to open the block editor: fix the exact block, exclude boilerplate headers if needed, and publish a clean revision.',
        ],
        zh: [
          '上传 PDF 后，后台 Worker 会逐页抽取正文、LaTeX 公式、表格与插图，并自动生成图表说明与向量索引。',
          '若个别扫描公式或示意图识别不理想，点击文档进入结构化块编辑器即可定点修改文字、排除页眉噪音并发布新修订版。',
        ],
      },
      bullets: {
        fr: [
          'Portée Classe vs TP : un badge indique sur quels TP le fichier est visible par l’assistant.',
          'En-têtes et pieds de page répétés sont automatiquement exclus de la recherche pour éviter le bruit.',
          'Tant qu’un document est en cours d’analyse, l’assistant continue d’utiliser la dernière révision publiée.',
        ],
        en: [
          'Class vs Lab scope: each document shows a badge indicating where the assistant can read it.',
          'Repeated slide headers/footers are automatically excluded from search to reduce noise.',
          'While a re-parse or edit draft runs, students keep seeing the last published revision without interruption.',
        ],
        zh: [
          '列表上的作用域标签会标明该课件对全班可见还是仅当前 TP 可见。',
          '跨多页重复出现的幻灯片页眉/导航栏会自动排除出检索，减少干扰。',
          '修改或重解析期间不影响学生使用——旧的已发布版本会无缝兜底，直到新版本发布。',
        ],
      },
    },
    {
      id: 'rules',
      icon: 'sparkles',
      title: {
        fr: '3. Règles pédagogiques (3 niveaux)',
        en: '3. Pedagogical rules (3 levels)',
        zh: '3. 三层教学规则与冲突检测',
      },
      summary: {
        fr: 'Façonnez la posture de l’assistant sans écrire de « prompt » complexe : des règles courtes, empilées sur trois niveaux.',
        en: 'Shape how the tutor teaches using short, plain-language rules stacked across three levels.',
        zh: '无需写复杂 Prompt，用简短自然语言在「班级 → TP → 学生」三层精准约束助教风格。',
      },
      visual: 'ruleInheritance',
      screenshot: {
        src: '/guide/teacher-rules.png',
        caption: {
          fr: 'Onglet Règles : règles héritées, règles locales, préréglages réutilisables et détecteur de contradictions.',
          en: 'Rules tab: inherited rules, local rules, reusable skill presets, and automatic conflict check.',
          zh: '规则管理页：清晰展示继承规则、本层规则、技能预设（Presets）与冲突检查。',
        },
      },
      paragraphs: {
        fr: [
          'Les règles actives de la Classe, du TP et éventuellement d’un Étudiant précis s’additionnent automatiquement à chaque réponse.',
          'Le bouton de vérification détecte les contradictions entre niveaux (par exemple : « toujours donner la solution » dans la classe vs « ne jamais donner le code complet » dans un TP).',
        ],
        en: [
          'Active rules from the Class, the current Lab, and (optionally) an individual Student are combined automatically on every turn.',
          'Use the built-in conflict checker to catch contradictions across levels before students hit them.',
        ],
        zh: [
          '每次回答时，系统会自动合并当前生效的「班级规则 + TP 规则 +（可选）学生个人规则」。',
          '内置的规则冲突检查按钮可以自动识别跨层矛盾（例如班级要求直接给示例，但某 TP 禁止给完整代码）。',
        ],
      },
      bullets: {
        fr: [
          'Préférez 3 à 6 règles courtes et concrètes plutôt qu’un long paragraphe.',
          'Enregistrez vos meilleures règles comme préréglages (Presets) pour les réutiliser d’un semestre à l’autre.',
          'Vous pouvez forcer la langue de réponse (ex. « Réponds toujours en français ») ; sinon l’assistant s’adapte automatiquement à la langue de l’étudiant.',
        ],
        en: [
          'Prefer 3–6 short, concrete rules over one long wall of text.',
          'Save your favorite rules as Presets to reuse across classes and semesters.',
          'Only specify a language rule if you want to enforce one (e.g. "Always answer in French"); otherwise the assistant automatically matches the student’s language.',
        ],
        zh: [
          '建议写 3–6 条简短明确的规则，比一整段长文效果更稳。',
          '常用教学法（如苏格拉底反问、先问思路再给提示）可保存为 Preset，跨班级一键复用。',
          '如无特殊要求不必写语种规则（助教默认跟随学生提问语言）；若课程要求强制法语或英语答复，写明一条即可生效。',
        ],
      },
    },
    {
      id: 'features',
      icon: 'terminal',
      title: {
        fr: '4. Outils et les deux interrupteurs Python',
        en: '4. Tool switches & the two Python toggles',
        zh: '4. 功能开关与「两个 Python」的区别',
      },
      summary: {
        fr: 'Comprendre exactement ce que contrôle chaque interrupteur (dont la distinction entre Python serveur et Python navigateur).',
        en: 'Know exactly what each feature toggle controls — especially server-side AI Python vs student browser Python.',
        zh: '一次分清每个开关的作用，重点区分「AI 服务端计算」与「学生浏览器运行 Python」。',
      },
      visual: 'pythonSplit',
      bullets: {
        fr: [
          'Calcul Python de l’assistant (serveur) : permet à l’IA d’exécuter du Python isolé pour vérifier un calcul numérique, simuler un algorithme ou tracer une courbe matplotlib affichée sous la réponse.',
          'Python dans le navigateur (étudiant) : affiche ou masque le bouton « Exécuter » sur les blocs de code dans le navigateur de l’étudiant (sandbox Pyodide local).',
          'Recherche web / Réflexion approfondie / Envoi de fichiers : configurables par défaut sur la Classe et personnalisables indépendamment pour chaque TP.',
        ],
        en: [
          'Assistant Python (server): lets the AI run sandboxed Python to verify calculations, test algorithms, or plot matplotlib figures shown directly under the answer.',
          'Browser Python (student): controls whether students can toggle local in-browser Python execution (Pyodide) on code blocks.',
          'Web search, Deep thinking, File upload: set defaults on the Class, then override per Lab whenever a specific session needs different permissions.',
        ],
        zh: [
          'AI 服务端 Python（辅助计算/画图）：允许助教在隔离沙箱里跑 Python 验算公式、验证代码并绘制 matplotlib 图表直接插在回答下方。',
          '学生浏览器 Python：仅控制学生端能否在自己浏览器里点击运行代码块（本地 Pyodide 沙箱），不影响 AI 服务端验算。',
          '联网搜索 / 深度思考 / 附件上传：均支持在「班级」设默认值，并在单个「TP」里按需单独覆盖。',
        ],
      },
      tip: {
        fr: 'En mécanique, maths ou traitement du signal, laissez le Python serveur activé : l’IA vérifie ses calculs et trace des graphes propres sans exposer de terminal aux étudiants.',
        en: 'For math, physics, or signal processing courses, keep Server Python enabled so the assistant verifies equations and draws plots automatically.',
        zh: '数理/力学/信号类课程推荐保持「AI 服务端 Python」开启：模型会自动验算数值并画图，哪怕关闭学生端浏览器运行也能享受准确计算。',
      },
    },
    {
      id: 'exam',
      icon: 'lock',
      title: {
        fr: '5. Mode examen (Exam Mode)',
        en: '5. Exam mode checklist',
        zh: '5. 考试模式配置清单',
      },
      summary: {
        fr: 'Restreignez instantanément les outils et sélectionnez au fichier près les documents autorisés pendant une épreuve.',
        en: 'Instantly lock down tools and whitelist the exact course documents permitted during a test.',
        zh: '考试期间一键收紧工具权限，并按文档粒度勾选白名单课件。',
      },
      visual: 'examMode',
      screenshot: {
        src: '/guide/teacher-settings.png',
        caption: {
          fr: 'Onglet Paramètres : interrupteur Mode examen et liste des fichiers explicitement autorisés.',
          en: 'Settings tab: Exam Mode toggle and the explicit whitelist of permitted course files.',
          zh: '设置页中的考试模式总开关与允许查阅的白名单课件勾选列表。',
        },
      },
      paragraphs: {
        fr: [
          'Lorsque le Mode examen est activé sur la classe, une bannière visible apparaît côté étudiant et toutes les dérogations de TP sont temporairement primées par la politique d’examen.',
          'Seuls les fichiers explicitement cochés dans la liste « Fichiers autorisés à l’examen » restent consultables par l’assistant — et les étudiants ne peuvent plus ouvrir les pages d’un document non autorisé, même via d’anciennes citations.',
        ],
        en: [
          'Turning on Exam Mode displays a clear banner to students and overrides per-lab relaxations across the class.',
          'Only documents explicitly checked in the Exam Files whitelist remain accessible to the assistant — students also cannot open non-whitelisted PDFs even from earlier chat citations.',
        ],
        zh: [
          '在班级开启「考试模式」后，学生界面会显示醒目横幅，并强制覆盖各 TP 原本放开的权限。',
          '助教只读取「考试允许文件」里明确勾选的课件；即便是学生历史对话里之前引用过的非白名单 PDF，在考试期间也会被拦截禁止打开。',
        ],
      },
      warning: {
        fr: 'Pensez à tester votre configuration dans l’onglet « Essai » avant l’épreuve, puis à désactiver le Mode examen à la fin de la séance.',
        en: 'Always verify your setup in the Test drive tab before the exam starts, and remember to switch Exam Mode off afterward.',
        zh: '考前务必进「试运行（Essai）」用一道题验证权限和白名单是否符合预期，考完记得关闭考试模式。',
      },
    },
    {
      id: 'monitor',
      icon: 'pulse',
      title: {
        fr: '6. Essai, analyse de classe et quotas',
        en: '6. Test drive, analytics & quotas',
        zh: '6. 试运行、学情分析与配额管理',
      },
      summary: {
        fr: 'Testez vos réglages en conditions réelles, repérez les notions bloquantes et gérez les demandes de quota.',
        en: 'Preview the student experience, spot struggling topics across the class, and approve quota refills.',
        zh: '上线前用试运行验收效果，课后通过数据分析与审计把握全班学习瓶颈。',
      },
      visual: 'teacherLoop',
      bullets: {
        fr: [
          'Onglet Essai (niveau TP) : discutez avec l’assistant exactement comme un étudiant (mêmes règles, mêmes cours, même aperçu au survol des citations) sans polluer les statistiques de classe.',
          'Onglet Analyse & Usage du cours : activité par jour/heure, pages de cours les plus sollicitées et synthèse pédagogique générable sur les difficultés fréquentes.',
          'Onglet Audit & Étudiants : consultez les échanges par étudiant, ajoutez une règle individuelle si besoin et traitez en un clic les demandes de réinitialisation de quota.',
        ],
        en: [
          'Test drive tab (Lab level): chat with the assistant under the exact student rules and documents (including citation hover previews) without skewing class analytics.',
          'Analytics & Course use tabs: daily/hourly activity heatmap, most-cited slides, and AI-assisted class difficulty summaries.',
          'Audit & Students tabs: review student conversations, add targeted rules for a student, and approve or ignore daily quota refill requests in one click.',
        ],
        zh: [
          '试运行（Essai，在 TP 菜单下）：完全模拟学生视角提问，验证规则遵从度与课件引用（同样支持页码悬停预览），且不污染全班统计。',
          '数据分析 & 课件使用率：查看活跃热力图、最常被引用的课件页，并可生成全班/单学生的重难点教学报告。',
          '审计 & 学生列表：回看学生完整对话、给个别学生添加针对性辅导规则，以及一键审批每日配额重置请求。',
        ],
      },
    },
  ],

  student: [
    {
      id: 'start',
      icon: 'compass',
      title: {
        fr: '1. Rejoindre une classe et bien poser sa question',
        en: '1. Join a class & ask clearly',
        zh: '1. 加入班级与高效提问',
      },
      summary: {
        fr: 'Rejoignez votre cours avec le code donné par l’enseignant, choisissez le bon TP et démarrez une discussion.',
        en: 'Enter your teacher’s invite code, pick the right lab, and start a focused conversation.',
        zh: '输入老师提供的 6 位邀请码入班，选定对应 TP 即可围绕课程资料展开对话。',
      },
      bullets: {
        fr: [
          'Cliquez sur « Rejoindre une classe » dans la barre latérale puis saisissez le code à 6 caractères.',
          'Sélectionnez le bon TP avant de poser votre question : l’assistant charge les polycopiés et règles dédiés à cette séance.',
          'Vous pouvez écrire en français, en anglais ou dans une autre langue : l’assistant répond dans votre langue (sauf si l’enseignant impose une langue de cours).',
        ],
        en: [
          'Click "Join a class" in the sidebar and enter the 6-character code from your teacher.',
          'Select the relevant lab before asking so the assistant loads the right handouts and lab rules.',
          'Ask in French, English, Chinese, or another language — the assistant replies in your language unless your teacher enforces a specific one.',
        ],
        zh: [
          '在左侧栏点击「加入班级」，输入老师给的 6 位邀请码即可加入。',
          '提问前先选中对应的 TP，助教会自动加载该 TP 专属的讲义和教学规则。',
          '支持法语、英语、中文等多种语言提问，默认用你提问的语言回复（除非老师规则强制指定了答复语言）。',
        ],
      },
      tip: {
        fr: 'Si votre question est très vague (ex. « Aide »), l’assistant vous proposera d’abord des choix rapides pour cibler le bon exercice ou chapitre.',
        en: 'If your question is broad (e.g. "Help"), the assistant may offer quick clarification chips so you can pick the exact exercise or chapter in one click.',
        zh: '提问太宽泛（如只打“帮帮我”）时，助教会自动弹出快捷选项让你一键选定章节或习题，比反复来回解释快得多。',
      },
    },
    {
      id: 'citations',
      icon: 'book',
      title: {
        fr: '2. Lire les citations et vérifier le cours',
        en: '2. Citations & source preview',
        zh: '2. 读懂引用胶囊与分屏核对原页',
      },
      summary: {
        fr: 'Chaque pastille bleue (ex. p.23) renvoie à un passage réellement lu dans le PDF du cours.',
        en: 'Every teal badge (e.g. p.23) links to an exact passage read from your course PDF.',
        zh: '回答中的青色页码胶囊（如 p.23）严格对应助教实际读过的课件原文，支持悬停预览与点击分屏。',
      },
      visual: 'citationHover',
      screenshot: {
        src: '/guide/student-source-split.png',
        caption: {
          fr: 'Cliquer sur une pastille p.23 ouvre le panneau de droite sur la vraie page du PDF avec le bloc cité surligné.',
          en: 'Clicking a citation pill opens the original PDF page on the right with the cited passage highlighted.',
          zh: '点击回答中的页码胶囊，右侧立刻分屏展开原始 PDF 页面并高亮对应段落。',
        },
      },
      bullets: {
        fr: [
          'Survolez une pastille p.23 pour voir un aperçu instantané de la page et de l’extrait cité.',
          'Cliquez sur la pastille (ou sur les cartes de diapositives sous la réponse) pour ouvrir le PDF original côte à côte avec surlignage.',
          'Quand vous copiez une réponse, les références sont automatiquement converties en numéros de pages lisibles avec la liste des sources.',
        ],
        en: [
          'Hover over any p.23 pill for an instant page thumbnail and excerpt preview.',
          'Click a pill (or any course slide card shown below the answer) to open the full PDF page side by side with highlights.',
          'Using the Copy button automatically converts citations into clean page numbers plus a Sources summary.',
        ],
        zh: [
          '鼠标悬停在 `p.23` 上即可弹出缩略图与规范排版后的原文摘录。',
          '点击胶囊（或回答下方展示的课件原页卡片）即可在右侧分屏查看完整原页和高亮框。',
          '点击回答下方复制按钮时，会自动把内部编号展开成 `(p.23)` 并附上页码来源清单。',
        ],
      },
      warning: {
        fr: 'Seules les affirmations accompagnées d’une pastille p.xx proviennent directement du cours. Vérifiez toujours les explications générales ou calculs critiques.',
        en: 'Only statements marked with a p.xx badge come directly from your course files. Always double-check general explanations or critical derivations.',
        zh: '只有带 `p.xx` 页码标记的内容才直接出自课程讲义；未标注出处的补充说明请结合课件自行核对。',
      },
    },
    {
      id: 'tools',
      icon: 'plus',
      title: {
        fr: '3. Menu « + » : pièces jointes et outils',
        en: '3. The "+" menu: files & tools',
        zh: '3. 「+」工具菜单与附件提问',
      },
      summary: {
        fr: 'Activez des outils selon votre besoin (réflexion approfondie, web, Python) ou joignez votre code et vos captures.',
        en: 'Toggle extra tools when needed (deep thinking, web search, browser Python) or attach code and screenshots.',
        zh: '按需开启深度思考、联网搜索或浏览器 Python，也可以直接拖入代码文件或题目截图。',
      },
      visual: 'studentTools',
      screenshot: {
        src: '/guide/student-tools-menu.png',
        caption: {
          fr: 'Le menu « + » regroupe l’envoi de fichiers, les options disponibles pour ce TP et la liste des documents du cours.',
          en: 'The "+" menu gives access to file upload, the tools enabled for this lab, and the course file list.',
          zh: '点击输入框左下角「+」即可上传文件、切换本 TP 允许的工具开关，并查看当前课程文件列表。',
        },
      },
      bullets: {
        fr: [
          'Réflexion approfondie : donne plus de budget de recherche et de vérification pour les exercices longs ou multi-documents.',
          'Recherche web : utile pour une documentation officielle ou une erreur de compilateur hors du cours (si autorisée par l’enseignant).',
          'Exécuter Python (navigateur) : permet de lancer et tester le code directement dans votre navigateur sans rien installer.',
          'Pièces jointes : glissez-déposez un fichier code, un PDF ou une photo d’énoncé directement dans la zone de saisie.',
        ],
        en: [
          'Deep thinking: gives the assistant a larger search and verification budget for complex or multi-document problems.',
          'Web search: helpful for external API docs or compiler errors outside the slides (when enabled by your teacher).',
          'Browser Python: lets you run Python snippets directly inside your browser sandbox with one click.',
          'Attachments: drag and drop source code, PDFs, or screenshots straight into the composer.',
        ],
        zh: [
          '深度思考：面对跨多份课件的综合大题或复杂推导时开启，助教会自动投入更多检索与验算步数。',
          '联网搜索：遇到课件外的库文档或报错信息时开启（需老师允许）。',
          '浏览器 Python：开启后可在回答的代码块上直接点击运行，无需本地配环境（AI 服务端算图由老师另行控制）。',
          '附件与截图：支持直接把代码文件、PDF 或题目截图拖入输入框一起提问。',
        ],
      },
    },
    {
      id: 'control',
      icon: 'settings',
      title: {
        fr: '4. Contrôler une réponse, mémoire et quotas',
        en: '4. Response controls, memory & quotas',
        zh: '4. 对话控制、个人记忆与每日配额',
      },
      summary: {
        fr: 'Interrompez une réponse en cours, reformulez sans perdre l’historique et suivez votre quota.',
        en: 'Stop a generation anytime, edit/retry questions cleanly, customize memory, and manage your daily quota.',
        zh: '随时中断回答、修改问题切换版本、管理「关于我」记忆以及申请补充配额。',
      },
      visual: 'sessionControls',
      bullets: {
        fr: [
          'Bouton Stop : interrompt immédiatement une génération longue sans bloquer la question suivante.',
          'Modifier / Régénérer : éditez votre dernière question et naviguez entre les versions avec ‹ 1/2 ›.',
          'Paramètres › Personnel : indiquez votre niveau ou vos préférences (« À propos de moi ») et activez ou coupez la mémoire entre séances.',
          'Quota atteint ? Ouvrez Paramètres › Utilisation (ou le bandeau en bas) pour envoyer en un clic une demande de recharge à votre enseignant.',
        ],
        en: [
          'Stop button: halts a long generation right away so you can refine your question immediately.',
          'Edit & Regenerate: refine a question and switch between versions with ‹ 1/2 › without losing earlier answers.',
          'Settings › Personal: share your background ("About me") and toggle cross-session memory on or off.',
          'Out of daily quota? Open Settings › Usage (or click the bottom banner) to request a refill from your teacher in one click.',
        ],
        zh: [
          '随时停止：回答偏题或耗时较长时点停止可立刻中断，马上追问不会卡死。',
          '编辑与多版本切换：修改上一条提问重新生成后，可用 `‹ 1/2 ›` 在新旧版本间自由切换。',
          '个人设置与记忆：在「设置 → 个人」填写背景偏好，并可随时开关跨会话记忆。',
          '配额用完：点击底部提示条或「设置 → 使用量」，一键向老师发送当日配额重置申请。',
        ],
      },
    },
  ],
};

/** Resolve localized text entry ({ fr, en, zh }) for the current UI language. */
export function pickLang(entry, lang) {
  if (entry == null) return '';
  if (typeof entry === 'string') return entry;
  return entry[lang] ?? entry.fr ?? entry.en ?? entry.zh ?? '';
}
