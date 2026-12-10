/**
 * guideContent.js — trilingual (fr / en / zh) illustrated handbook for
 * teachers and students, rendered inside HelpCenterModal.
 *
 * Every chapter uses interleaved `steps` pairing concise instructions with
 * real annotated screenshots (frontend/public/guide/*.webp) plus optional
 * conceptual schematics (GuideVisuals.jsx).
 */

export const GUIDE_UI = {
  fr: {
    teacherTitle: 'Guide enseignant',
    teacherSubtitle: 'Tout configurer en un coup d’œil : classes, PDF, règles, Python, examens et suivi.',
    studentTitle: 'Guide étudiant',
    studentSubtitle: 'Rejoindre un cours, vérifier les citations, utiliser le menu « + » et suivre son quota.',
    replayTour: 'Revoir la visite guidée',
    printGuide: 'Imprimer / PDF',
    close: 'Fermer',
    zoomHint: 'Agrandir',
    showMarkers: 'Afficher les repères',
    hideMarkers: 'Masquer les repères',
    tipLabel: 'Bon réflexe',
    warningLabel: 'Point d’attention',
    allSectionsPrintNote: 'Guide complet Edu-LLM',
  },
  en: {
    teacherTitle: 'Teacher Guide',
    teacherSubtitle: 'Visual walkthrough of classes, PDF review, rules, Python switches, exam mode, and analytics.',
    studentTitle: 'Student Guide',
    studentSubtitle: 'Join a class, verify every citation against the PDF, use the "+" menu, and manage quotas.',
    replayTour: 'Replay quick tour',
    printGuide: 'Print / PDF',
    close: 'Close',
    zoomHint: 'Enlarge',
    showMarkers: 'Show pins',
    hideMarkers: 'Hide pins',
    tipLabel: 'Good practice',
    warningLabel: 'Watch out',
    allSectionsPrintNote: 'Complete Edu-LLM Guide',
  },
  zh: {
    teacherTitle: '教师使用指南',
    teacherSubtitle: '图文分步说明：建班邀请、课件解析校对、三层规则、双 Python 开关、考试模式与学情分析。',
    studentTitle: '学生使用指南',
    studentSubtitle: '图文分步说明：扫码入班、悬停/分屏核对页码出处、「+」工具菜单与个人配额管理。',
    replayTour: '重播界面引导',
    printGuide: '打印 / 导出 PDF',
    close: '关闭',
    zoomHint: '点击放大',
    showMarkers: '显示标注点',
    hideMarkers: '隐藏标注点',
    tipLabel: '实用建议',
    warningLabel: '注意事项',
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
        fr: 'Organisez chaque matière en Classe (partagée) et en TP (séances ou chapitres), puis partagez le code à 6 caractères.',
        en: 'Organize each subject into a shared Class and individual Labs, then share the 6-character invite code.',
        zh: '用「班级（全课共享）→ TP（单次实验/章节）」组织课程，学生凭 6 位邀请码自主加入。',
      },
      steps: [
        {
          title: {
            fr: 'Créer une classe, copier le code et ajouter des TP',
            en: 'Create a class, share the invite code, and add labs',
            zh: '新建班级、查看 6 位邀请码并添加 TP',
          },
          desc: {
            fr: 'Toute classe possède son code d’invitation unique visible en permanence dans la barre latérale. Les cours déposés sur la classe sont automatiquement visibles dans tous ses TP.',
            en: 'Each class displays its 6-character invite code right in the sidebar. Files and rules attached to the class apply to every lab inside it.',
            zh: '左侧树形目录会直接显示每门班级的 6 位邀请码；上传到班级的讲义与规则会自动继承到该班全部 TP。',
          },
          screenshot: {
            src: '/guide/teacher-classes-sidebar.webp',
            caption: {
              fr: 'Barre latérale enseignant : arborescence Classes › TP et codes d’invitation.',
              en: 'Teacher sidebar showing Classes › Labs hierarchy and 6-character invite codes.',
              zh: '教师侧边栏：班级与 TP 两级目录及 6 位邀请码一览。',
            },
            callouts: [
              { x: 16.5, y: 8.9, label: { fr: 'Créer une nouvelle classe (UE / matière)', en: 'Create a new class (subject)', zh: '点击新建班级（对应一门课程）' } },
              { x: 17.8, y: 79.9, label: { fr: 'Code d’invitation à 6 caractères à communiquer aux étudiants', en: '6-character student invite code', zh: '发给学生的 6 位入班邀请码' } },
              { x: 15.0, y: 29.8, label: { fr: 'Ajouter un TP ou une séance sous la classe', en: 'Add a lab session under the class', zh: '在当前班级下新增一个 TP / 章节' } },
            ],
          },
        },
        {
          title: {
            fr: 'Verrouiller un TP ou personnaliser ses options',
            en: 'Lock a lab or override its defaults',
            zh: '按需锁定 TP 或单独覆写权限',
          },
          desc: {
            fr: 'Cliquez sur un TP puis ouvrez « Paramètres » pour le passer en lecture seule après la séance, ou pour ajuster ses outils par rapport aux réglages de la classe.',
            en: 'Select any lab and open Settings to make it read-only once finished, or override individual tool switches for that session.',
            zh: '选中某个 TP 后进入「设置」，可一键锁定该 TP（学生保留聊天记录但只读），或让工具权限与班级默认保持不同。',
          },
          screenshot: {
            src: '/guide/teacher-lab-settings.webp',
            caption: {
              fr: 'Onglet Paramètres d’un TP : verrouillage et dérogations par rapport à la classe.',
              en: 'Lab Settings tab: lock toggle and per-lab feature overrides.',
              zh: 'TP 设置页：一键锁定与单 TP 权限微调。',
            },
            callouts: [
              { x: 69.0, y: 31.8, label: { fr: 'Verrouiller : garde l’historique lisible mais bloque toute nouvelle question', en: 'Lock lab: preserves chat history in read-only mode', zh: '锁定 TP：学生仍可回看历史，但不能继续发消息' } },
              { x: 67.9, y: 54.5, label: { fr: 'Menu « Comme la classe / Activé / Désactivé » par outil', en: 'Per-feature Inherit / On / Off override selector', zh: '逐项选择「随班级 / 开启 / 关闭」' } },
            ],
          },
        },
      ],
      tip: {
        fr: 'Déposez les cours magistraux (CM) au niveau de la Classe pour éviter les doublons, et gardez les sujets spécifiques dans chaque TP.',
        en: 'Upload core lecture slides at the Class level once, and place assignment handouts inside each Lab.',
        zh: '全学期共用的讲义（CM）传到「班级」层，单次实验题单传到对应「TP」层，管理最清爽。',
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
        fr: 'Déposez vos PDF, suivez leur indexation et corrigez au besoin un bloc précis page par page.',
        en: 'Upload PDFs, track parsing progress, and inspect or refine any parsed page block by block.',
        zh: '上传 PDF 后自动逐页提取文字、公式与图表，必要时还能逐页打开编辑器定点修正。',
      },
      visual: 'docPipeline',
      steps: [
        {
          title: {
            fr: 'Déposer des PDF et vérifier leur statut « prêt »',
            en: 'Upload PDFs and check their "ready" status',
            zh: '批量上传 PDF 并确认状态变成「就绪」',
          },
          desc: {
            fr: 'Ajoutez un ou plusieurs PDF puis cliquez sur « Envoyer ». Les badges verts indiquent le nombre de pages et de blocs indexés ; cliquez sur n’importe quel document pour l’inspecter.',
            en: 'Pick one or multiple PDFs and click Upload. Green badges show page and chunk counts; click any file row to inspect its parsed pages.',
            zh: '选择多份 PDF 后点击发送。绿色徽章表示已解析完成及页数/分块数；点击任意文件行即可进入校对详情。',
          },
          screenshot: {
            src: '/guide/teacher-documents-list.webp',
            caption: {
              fr: 'Onglet Fichiers : envoi groupé, portée (Classe ou TP) et statut d’indexation.',
              en: 'Documents tab: multi-file upload, Class/Lab scope tag, and ready status.',
              zh: '文件管理页：多文件上传入口、作用域标签与解析状态一览。',
            },
            callouts: [
              { x: 30.0, y: 42.2, label: { fr: 'Ajouter un ou plusieurs PDF puis lancer l’envoi', en: 'Pick PDF files and start upload', zh: '添加多份 PDF 并点击发送' } },
              { x: 36.0, y: 52.4, label: { fr: 'Cliquer sur la ligne d’un document pour ouvrir son inspecteur de blocs', en: 'Click any file row to open the block inspector', zh: '点击文档行即可打开逐页块级编辑器' } },
              { x: 86.0, y: 52.4, label: { fr: 'Badge « prêt », nombre de pages et nombre de blocs indexés', en: 'Ready status badge with page and chunk counts', zh: '已就绪状态与解析页数、检索分块数' } },
            ],
          },
        },
        {
          title: {
            fr: 'Inspecter une diapositive et corriger un bloc si besoin',
            en: 'Inspect any slide and fix a block if needed',
            zh: '对照原始 PDF 页面校对或修正识别块',
          },
          desc: {
            fr: 'L’inspecteur affiche le sommaire des pages à gauche, la vraie diapositive à droite et le texte/LaTeX extrait juste dessous. Tant qu’une nouvelle révision n’est pas publiée, les étudiants utilisent la version précédente sans coupure.',
            en: 'See the page outline on the left, the rendered slide on the right, and extracted blocks underneath. Students continue using the published revision while you edit a draft.',
            zh: '左侧是目录导航，右侧显示原版幻灯片与下方提取出的文字/公式块；编辑草稿并重新索引期间，学生仍无缝使用已发布的旧版。',
          },
          screenshot: {
            src: '/guide/teacher-doc-editor.webp',
            caption: {
              fr: 'Éditeur structuré : sélecteur de version, plan des pages et aperçu haute définition.',
              en: 'Block editor: version switcher, page outline, and high-resolution slide preview.',
              zh: '结构化编辑器：版本切换、页面大纲与原始页面对照。',
            },
            callouts: [
              { x: 53.4, y: 32.2, label: { fr: 'Changer de révision, relire le PDF ou télécharger l’original', en: 'Switch revision, reparse, or download original PDF', zh: '切换修订版本、触发重解析或下载原 PDF' } },
              { x: 31.2, y: 58.5, label: { fr: 'Naviguer page par page dans le plan du document', en: 'Jump directly to any slide in the outline', zh: '按目录快速跳转到任意页码' } },
              { x: 64.5, y: 66.8, label: { fr: 'Aperçu exact de la page avec zones détectées (blocs modifiables dessous)', en: 'Rendered slide with detected regions (editable blocks below)', zh: '原页图像与标注区（下方可定点改文字、公式或排除噪音块）' } },
            ],
          },
        },
      ],
    },

    {
      id: 'rules',
      icon: 'sparkles',
      title: {
        fr: '3. Règles pédagogiques (3 niveaux)',
        en: '3. Pedagogical rules (3 levels)',
        zh: '3. 三层教学规则与预设',
      },
      summary: {
        fr: 'Pilotez la posture de l’assistant sans écrire de prompt technique grâce à l’empilement Classe › TP › Étudiant.',
        en: 'Guide tutor behavior without prompt engineering by stacking Class › Lab › Student rules.',
        zh: '无需写复杂 Prompt，通过「班级 → TP → 学生」三层简短自然语言规则精准控制助教教法。',
      },
      visual: 'ruleInheritance',
      steps: [
        {
          title: {
            fr: 'Combiner règles héritées, préréglages et règles personnelles',
            en: 'Combine inherited rules, presets, and custom rules',
            zh: '查看继承规则并一键添加预设或自定义规则',
          },
          desc: {
            fr: 'En haut apparaissent les règles héritées de la classe ; dessous, ajoutez en un clic des préréglages éprouvés (« Guide, don’t solve », « Step by step ») ou vos propres règles réutilisables.',
            en: 'Inherited class rules sit at the top; below them, toggle ready-made pedagogical presets or write reusable rules saved across all your classes.',
            zh: '上方灰色区显示从所属班级自动继承的规则；下方可直接点选内置教学法预设（Presets），或保存跨班级复用的自定义规则。',
          },
          screenshot: {
            src: '/guide/teacher-rules-lab.webp',
            caption: {
              fr: 'Onglet Règles d’un TP : règles héritées de la classe, préréglages en un clic et Mes règles.',
              en: 'Lab Rules tab: inherited class rules, one-click presets, and saved teacher rules.',
              zh: 'TP 规则页：上方显示班级继承规则，下方支持一键启停预设和自定义规则。',
            },
            callouts: [
              { x: 42.0, y: 37.5, label: { fr: 'Règles héritées de la classe parente (modifiables au niveau Classe)', en: 'Inherited class rules (edited at the Class level)', zh: '来自所属班级的继承规则' } },
              { x: 42.0, y: 62.5, label: { fr: 'Règles prêtes à l’emploi : un clic active, un clic retire', en: 'Ready-made presets: click once to add, again to remove', zh: '即点即用的教学预设标签' } },
              { x: 44.0, y: 80.5, label: { fr: '« Mes règles » sauvegardées d’un cours à l’autre + bouton personnalisé', en: 'Your saved cross-class rules + custom rule editor', zh: '教师个人跨班级复用规则库与自定义入口' } },
            ],
          },
        },
      ],
      tip: {
        fr: 'Gardez 3 à 6 règles courtes et précises. L’assistant détecte déjà automatiquement la langue de l’étudiant, inutile d’ajouter une règle de langue sauf si vous voulez la forcer.',
        en: 'Keep 3–6 short rules. The tutor already mirrors the student’s language automatically unless you explicitly enforce a course language.',
        zh: '保持 3–6 条简短规则效果最稳；助教默认自动识别学生提问语言，仅当课程要求强制用单一语言答复时才需要写语种规则。',
      },
    },

    {
      id: 'features',
      icon: 'terminal',
      title: {
        fr: '4. Outils et les deux interrupteurs Python',
        en: '4. Tool switches & the two Python toggles',
        zh: '4. 功能开关与「两个 Python」',
      },
      summary: {
        fr: 'Distinguez clairement le Python serveur de l’assistant (calculs et graphiques) du Python exécuté côté navigateur étudiant.',
        en: 'Understand what each switch controls — especially server-side AI Python vs student in-browser Python.',
        zh: '分清「AI 服务端计算与画图」与「学生浏览器运行代码」两个开关，避免误关模型验算能力。',
      },
      visual: 'pythonSplit',
      steps: [
        {
          title: {
            fr: 'Régler les 5 fonctions sur la classe et ajuster par TP',
            en: 'Set the 5 class defaults and override per lab',
            zh: '在班级统一配置 5 个功能开关并按 TP 微调',
          },
          desc: {
            fr: 'Les interrupteurs principaux définissent le comportement par défaut de toute la classe. Juste en dessous, le tableau « Par TP » permet d’activer ou bloquer une fonction séance par séance.',
            en: 'Master switches define class-wide defaults. Directly underneath, the per-lab table lets you override any capability for a specific lab.',
            zh: '上方 5 个开关控制全班默认策略；下方「按 TP」矩阵可针对单个实验临时放开或关闭某一项能力。',
          },
          screenshot: {
            src: '/guide/teacher-features-switches.webp',
            caption: {
              fr: 'Paramètres › Ce que les étudiants peuvent utiliser : les deux interrupteurs Python et le tableau Par TP.',
              en: 'Class Settings: the two distinct Python switches and the per-lab override table.',
              zh: '班级功能权限区：重点区分两个 Python 开关与下方的单 TP 覆盖表。',
            },
            callouts: [
              { x: 75.5, y: 52.5, label: { fr: 'Calculs & graphiques IA (serveur) : l’IA vérifie les calculs et trace des figures', en: 'AI Server Python: model checks math and plots figures automatically', zh: 'AI 服务端 Python：助教自动在隔离沙箱验算并画出 matplotlib 图表' } },
              { x: 75.5, y: 62.5, label: { fr: 'Python navigateur (étudiant) : affiche ou masque le bouton Exécuter pour l’élève', en: 'Browser Python: shows or hides the local Run button for students', zh: '学生浏览器 Python：仅控制学生端代码块上是否显示“运行”开关' } },
              { x: 71.0, y: 79.0, label: { fr: 'Tableau Par TP : chaque séance peut hériter ou déroger individuellement', en: 'Per-lab matrix: inherit class defaults or override per session', zh: '按 TP 覆写表格：可让某个 TP 单独开启或禁用某功能' } },
            ],
          },
        },
      ],
      tip: {
        fr: 'En mécanique, maths ou physique, gardez « Calculs & graphiques IA (serveur) » activé même si vous coupez le Python navigateur : les réponses restent vérifiées numériquement.',
        en: 'In math, mechanics, or physics classes, keep AI Server Python ON even when Student Browser Python is OFF so derivations stay verified.',
        zh: '数理/力学课程建议始终保持「AI 服务端 Python」开启，即使禁止学生在前端运行代码，模型仍能自动验算和出图。',
      },
    },

    {
      id: 'exam',
      icon: 'lock',
      title: {
        fr: '5. Mode examen (Exam Mode)',
        en: '5. Exam mode checklist',
        zh: '5. 考试模式全流程',
      },
      summary: {
        fr: 'Masquez les anciennes discussions, autorisez les PDF et choisissez au besoin les outils d’examen (tous fermés par défaut).',
        en: 'Hide pre-exam chats, whitelist exact PDFs, and optionally allow specific exam tools (all off by default).',
        zh: '一键切换考场状态：隐藏考前旧对话、勾定白名单课件，并可按需单独放行考试工具（默认全关）。',
      },
      visual: 'examMode',
      steps: [
        {
          title: {
            fr: 'Préparer les outils autorisés et la liste des fichiers d’examen',
            en: 'Choose exam tools and whitelist permitted PDFs',
            zh: '配置考试期间允许的工具与白名单课件',
          },
          desc: {
            fr: 'Hors examen, la section « Préparer l’examen » reste repliée pour ne pas encombrer la page. En mode examen, les outils sont fermés par défaut : cliquez sur une pastille (ex. Python IA) pour l’autoriser sans toucher à vos réglages habituels.',
            en: 'While Exam Mode is off, the exam setup section stays neatly collapsed. During an exam, tools default to OFF for safety — click any chip (such as AI Python) to allow it without changing your normal class switches.',
            zh: '平时关着考试模式时，「考前配置」默认折叠不占空间；开启后，5 个工具默认全关保证安全，点击对应胶囊（如 AI Python）即可单独放行，考完自动恢复下方平时设置。',
          },
          screenshot: {
            src: '/guide/teacher-exam-mode.webp',
            caption: {
              fr: 'Côté enseignant : Mode examen activé, « Python IA » autorisé et 3 documents ouverts.',
              en: 'Teacher view: Exam Mode on, AI Python allowed for the exam, and 3 PDFs whitelisted.',
              zh: '教师端视图：开启考试模式，单独放行「AI Python」并开放 3 份白名单课件。',
            },
            callouts: [
              { x: 88.0, y: 13.1, label: { fr: 'Interrupteur général Mode examen (repliable avant l’épreuve)', en: 'Master Exam Mode toggle (setup collapses when off)', zh: '考试模式总开关（平时可折叠收起考前配置）' } },
              { x: 81.5, y: 48.3, label: { fr: 'Pastilles d’outils d’examen (fermées par défaut, cliquables à la carte)', en: 'Exam tool chips (off by default — click to allow e.g. AI Python)', zh: '考试工具胶囊行（默认全关，按需点亮想放行的工具）' } },
              { x: 3.2, y: 83.4, label: { fr: 'Cocher les seuls PDF consultables pendant l’épreuve', en: 'Tick the exact course files allowed during the exam', zh: '逐份勾选考试期间允许查阅的白名单 PDF' } },
            ],
          },
        },
        {
          title: {
            fr: 'Aperçu exact de l’écran étudiant pendant l’examen',
            en: 'What your students see during the exam',
            zh: '学生在考场界面看到的实时效果',
          },
          desc: {
            fr: 'Un bandeau ambré prévient immédiatement les étudiants : seules les ressources et options d’examen choisies restent actives, et les conversations antérieures sont masquées jusqu’à la fin de l’épreuve.',
            en: 'An amber banner informs students immediately: only your whitelisted files and chosen exam tools stay active, while pre-exam chats remain hidden until Exam Mode ends.',
            zh: '学生页面顶部会出现醒目的黄色考试提示条，只有白名单课件与老师勾选允许的考试工具可用，考前历史对话在考试结束前会被自动隐藏。',
          },
          screenshot: {
            src: '/guide/student-exam-banner.webp',
            caption: {
              fr: 'Côté étudiant lorsque Mode examen est actif : bandeau visible et politique appliquée.',
              en: 'Student view with Exam Mode active: warning banner and exam rules applied.',
              zh: '学生端视图：顶部考试横幅与输入框「Examen」标识。',
            },
            callouts: [
              { x: 60.3, y: 12.8, label: { fr: 'Bandeau rappelant l’état des fichiers ouverts et le masquage de l’historique', en: 'Banner stating allowed files and hidden pre-exam chats', zh: '顶部横幅清楚说明考场限制及历史隐藏状态' } },
              { x: 42.5, y: 53.2, label: { fr: 'Badge « Examen » dans la zone de saisie (outils non autorisés grisés)', en: 'Exam indicator inside composer (disallowed tools locked)', zh: '输入框内显示「Examen」标识（未放行工具自动锁定）' } },
            ],
          },
        },
      ],
      warning: {
        fr: 'Vérifiez toujours votre configuration dans l’onglet « Essai » avant l’heure H, et pensez à désactiver le Mode examen à la fin de l’épreuve.',
        en: 'Verify your whitelist and allowed tools in Test drive before the exam starts, and turn Exam Mode back off afterward.',
        zh: '开考前务必到「试运行（Essai）」用一道题验证权限和白名单是否符合预期，考试结束后记得关闭总开关。',
      },
    },

    {
      id: 'monitor',
      icon: 'pulse',
      title: {
        fr: '6. Essai, analyse de classe et audit',
        en: '6. Test drive, analytics & audit',
        zh: '6. 试运行、学情分析与会话审计',
      },
      summary: {
        fr: 'Testez votre TP en conditions réelles, suivez l’activité de la classe et inspectez les conversations étudiantes.',
        en: 'Preview the student experience, monitor class engagement, and audit conversations with AI summaries.',
        zh: '开课前用「试运行」像学生一样实测助教效果，课后在「分析」和「审计」掌握全班难点与配额。',
      },
      visual: 'teacherLoop',
      steps: [
        {
          title: {
            fr: 'Prévisualiser le TP dans l’onglet « Essai »',
            en: 'Preview the lab in Test drive',
            zh: '在「Essai 试运行」用学生视角提前验收',
          },
          desc: {
            fr: 'Cliquez sur « Démarrer l’essai » pour tester vos règles et PDF avec la vraie interface étudiante (citations, aperçu, menu « + »), sans jamais polluer les statistiques de la classe.',
            en: 'Launch a test chat using your exact lab rules, documents, and "+" tools — completely excluded from class analytics and student profiles.',
            zh: '无需切换账号，直接在「Essai」里加载完全相同的学生界面、规则、课件与「+」工具开展实测，且不计入班级分析。',
          },
          screenshot: {
            src: '/guide/teacher-testdrive.webp',
            caption: {
              fr: 'Onglet Essai : test en conditions réelles sans impact sur les statistiques.',
              en: 'Test drive tab: true student-view sandbox isolated from analytics.',
              zh: '试运行界面：右上角可一键重新开始，底部支持直接调用当前 TP 的工具菜单。',
            },
            callouts: [
              { x: 84.5, y: 24.8, label: { fr: 'Réinitialiser la conversation de test en un clic', en: 'Start a fresh test conversation anytime', zh: '点击右上角立即重启一轮新测试' } },
              { x: 36.8, y: 86.6, label: { fr: 'Menu « + » reflétant exactement les outils autorisés pour ce TP', en: 'Exact "+" menu permissions inherited by students in this lab', zh: '「+」菜单实时反映该 TP 学生的实际可用工具' } },
              { x: 72.0, y: 81.5, label: { fr: 'Tester une question type de TP avant la séance', en: 'Try a real lab prompt before class starts', zh: '开课前试问典型题目，检查规则与引文是否达标' } },
            ],
          },
        },
        {
          title: {
            fr: 'Lire le tableau de bord Analyse et les quotas',
            en: 'Monitor the Analytics dashboard & quotas',
            zh: '查看班级学情分析与一键重置配额',
          },
          desc: {
            fr: 'Repérez d’un coup d’œil la participation sur 7 jours, la part des sources ouvertes par les élèves, les pics horaires et la liste des étudiants bloqués par leur quota.',
            en: 'Track 7-day active students, how often citation slides are actually opened, hourly heatmaps, and per-student quota usage.',
            zh: '一目了然查看近 7 天活跃人数、学生点开原文引用的比例、全天提问热力图以及每位同学的配额进度。',
          },
          screenshot: {
            src: '/guide/teacher-analytics.webp',
            caption: {
              fr: 'Onglet Analyse : indicateurs clés, volume quotidien et carte horaire.',
              en: 'Analytics tab: KPI cards, 30-day activity bars, and hourly heatmap.',
              zh: '数据分析页：核心指标卡片、30 天提问柱状图与分时段热力图。',
            },
            callouts: [
              { x: 41.2, y: 35.7, label: { fr: 'KPIs : étudiants actifs, questions, sources ouvertes et pouces bas', en: 'Key metrics: active students, opened sources, and thumbs down', zh: '关键指标：活跃度、提问数、原文点击率及差评数' } },
              { x: 41.2, y: 65.7, label: { fr: 'Activité quotidienne sur les 30 derniers jours', en: '30-day daily question volume', zh: '近 30 天每日提问数量趋势' } },
              { x: 78.8, y: 65.7, label: { fr: 'Heures de pointe : identifie quand les élèves travaillent le plus', en: 'Hourly heatmap showing peak study times', zh: '按周几×小时统计的提问热力图' } },
            ],
          },
        },
        {
          title: {
            fr: 'Auditer les conversations, chercher une question ou générer un rapport IA',
            en: 'Audit chats, search questions & generate an AI summary',
            zh: '按学生审计对话、搜索问题与生成学情 AI 报告',
          },
          desc: {
            fr: 'Dans l’onglet Audit du TP, dépliez les échanges de chaque étudiant, repérez les questions modifiées ou régénérées, cherchez un mot-clé précis ou générez une synthèse des notions bloquantes.',
            en: 'Inspect each student’s threads (including edited or regenerated question versions), search by keyword, check slide usage, or generate a pedagogical AI summary.',
            zh: '在 TP 的「Audit 审计」下可逐位学生展开历史问答（含修改重问旧版本）、按关键词检索问题、查看课件被引用统计或一键生成 AI 教学诊断报告。',
          },
          screenshot: {
            src: '/guide/teacher-students-audit.webp',
            caption: {
              fr: 'Onglet Audit d’un TP : vues par étudiant, recherche de question et rapport IA.',
              en: 'Lab Audit tab: student list, question search, course use, and AI report.',
              zh: 'TP 审计页：按学生浏览、问题搜索、课件引用与 AI 报告切换栏。',
            },
            callouts: [
              { x: 43.0, y: 28.0, label: { fr: 'Basculer entre Par étudiant, Chercher, Usage du cours et Rapport IA', en: 'Switch between By student, Search question, Course use, and AI report', zh: '在按学生、搜问题、课件使用率与 AI 报告间切换' } },
              { x: 36.0, y: 34.0, label: { fr: 'Filtrer uniquement les questions éditées/régénérées par les élèves', en: 'Filter to conversations with edited or regenerated versions', zh: '一键筛选包含修改/重新生成记录的对话' } },
              { x: 43.0, y: 44.0, label: { fr: 'Badge ambré signalant les versions antérieures consultables dans le fil', en: 'Amber badge highlighting older edited question versions', zh: '黄色角标提示该生有可回溯的修改前版本记录' } },
            ],
          },
        },
      ],
    },
  ],

  student: [
    {
      id: 'start',
      icon: 'compass',
      title: {
        fr: '1. Rejoindre une classe et démarrer',
        en: '1. Join a class & get started',
        zh: '1. 加入班级与快速开始',
      },
      summary: {
        fr: 'Saisissez le code à 6 caractères de votre enseignant, sélectionnez le bon TP et utilisez les suggestions si besoin.',
        en: 'Enter your teacher’s 6-character invite code, select the active lab, and use quick clarification chips when offered.',
        zh: '输入老师给的 6 位邀请码即可入班，选对 TP 后就能直接围绕课堂资料展开提问。',
      },
      steps: [
        {
          title: {
            fr: 'Rejoindre une classe avec le code à 6 caractères',
            en: 'Join a class with the 6-character invite code',
            zh: '点击「加入班级」并填入 6 位邀请码',
          },
          desc: {
            fr: 'Ouvrez le sélecteur de cours en haut à gauche puis cliquez sur « Rejoindre une classe ». Collez ou tapez le code donné par l’enseignant pour débloquer tous les TP associés.',
            en: 'Open the course picker at the top left and click "Join a class". Type or paste the 6-character code from your teacher to unlock all labs in that class.',
            zh: '在左侧顶部打开课程选择器，点击「加入班级」，输入或直接粘贴 6 位邀请码即可解锁该班全部 TP。',
          },
          screenshot: {
            src: '/guide/student-join-modal.webp',
            caption: {
              fr: 'Fenêtre Rejoindre une classe : collage automatique accepté sur les 6 cases.',
              en: 'Join a class dialog: supports pasting the full 6-character code directly.',
              zh: '加入班级弹窗：支持把 6 位验证码直接粘贴进方格。',
            },
            callouts: [
              { x: 48.1, y: 28.6, label: { fr: 'Saisir ou coller les 6 caractères du code d’invitation', en: 'Type or paste the 6-character invite code', zh: '输入或直接粘贴老师给出的 6 位字符' } },
              { x: 50.0, y: 37.4, label: { fr: 'Valider pour afficher la classe et ses TP dans la barre latérale', en: 'Confirm to add the class and its labs to your sidebar', zh: '确认加入，班级与 TP 会立刻出现在左侧栏' } },
            ],
          },
        },
        {
          title: {
            fr: 'Choisir le bon TP et cliquer sur les choix rapides',
            en: 'Select the right lab and use clarification chips',
            zh: '选定对应 TP 并善用快捷聚焦选项',
          },
          desc: {
            fr: 'Sélectionnez toujours le bon TP dans la barre latérale avant d’écrire. Si votre question est très large (ex. « Aide »), l’assistant propose des choix cliquables pour viser directement le bon fichier ou chapitre.',
            en: 'Pick the right lab in the sidebar before asking. When a prompt is broad (e.g. "Help"), the assistant shows clickable options to narrow down the exact topic.',
            zh: '提问前先确认左上角选对了当前 TP；当你问得比较宽泛（如仅输入“帮我”）时，助教会主动给出主题选项，点选即深入。',
          },
          screenshot: {
            src: '/guide/student-clarification.webp',
            caption: {
              fr: 'Sélecteur Classe › TP à gauche et boutons de clarification cliquables en un geste.',
              en: 'Sidebar lab picker on the left and clickable clarification options in chat.',
              zh: '左侧确认班级与 TP 切换器，右侧对话区直接点选细化方向。',
            },
            callouts: [
              { x: 10.3, y: 21.2, label: { fr: 'Vérifier ou changer de Classe › TP avant de poser une question', en: 'Check or switch Class › Lab before starting a question', zh: '提问前在此核对或切换当前所在的班级与 TP' } },
              { x: 51.8, y: 32.1, label: { fr: 'Choix rapides cliquables pour cibler un chapitre ou un document', en: 'Clickable quick chips to pinpoint a chapter or file', zh: '一键点击可选方向，省去大段描述背景' } },
            ],
          },
        },
      ],
      tip: {
        fr: 'Vous pouvez écrire en français, en anglais ou en chinois : l’assistant suit votre langue par défaut (sauf si l’enseignant a verrouillé une langue de cours).',
        en: 'Ask in French, English, or any other language — the assistant matches your language automatically unless your teacher enforces a course language.',
        zh: '支持法语、英语、中文提问，助教默认用你提问的语言回复（除非老师规则强制规定了固定语言）。',
      },
    },

    {
      id: 'citations',
      icon: 'book',
      title: {
        fr: '2. Lire les citations et vérifier le cours',
        en: '2. Citations & source preview',
        zh: '2. 读懂引用胶囊与核对原页',
      },
      summary: {
        fr: 'Survolez une pastille p.xx pour un aperçu rapide, cliquez pour ouvrir la vraie page surlignée et parcourez les extraits du cours.',
        en: 'Hover any p.xx pill for an instant thumbnail, click it to open the highlighted PDF side by side, or browse inline slide cards.',
        zh: '鼠标悬停看摘录卡片，点击就在右侧分屏打开原版 PDF 高亮段落，还能直接浏览回答内嵌的课件原页图。',
      },
      visual: 'citationHover',
      steps: [
        {
          title: {
            fr: 'Survoler une pastille p.xx pour voir l’aperçu instantané',
            en: 'Hover any p.xx badge for an instant slide preview',
            zh: '鼠标悬停 p.xx 胶囊，秒看原页缩略图与摘录',
          },
          desc: {
            fr: 'Chaque pastille bleue dans une réponse renvoie à une page réellement consultée dans les PDF du cours. Posez simplement le curseur dessus pour afficher la miniature de la diapositive et l’extrait exact.',
            en: 'Every teal badge links to a verified PDF page read by the assistant. Hover over it to peek at the slide thumbnail and exact quote without leaving your spot.',
            zh: '正文里的每一枚页码标签都来自助教真实读过的课件页。鼠标悬停即可预览缩略图和对应文字片段，无需离开当前阅读位置。',
          },
          screenshot: {
            src: '/guide/student-citation-hover.webp',
            caption: {
              fr: 'Infobulle au survol sur p.20 : nom du PDF, numéro de page, miniature et citation exacte.',
              en: 'Hover popover on p.20: filename, page number, slide preview, and exact snippet.',
              zh: '悬停 p.20 触发的即时预览卡：含文件名、页面缩略图与精确引用句。',
            },
            callouts: [
              { x: 71.0, y: 16.0, label: { fr: 'Pastille cliquable renvoyant à une page exacte du PDF', en: 'Clickable citation pill anchored to the PDF page', zh: '可交互页码胶囊，直接对应 PDF 具体页' } },
              { x: 75.0, y: 36.0, label: { fr: 'Carte d’aperçu au survol avec miniature de la diapositive et extrait', en: 'Instant hover card showing slide thumbnail and quoted passage', zh: '悬停即现的幻灯片缩略图与摘录卡片' } },
            ],
          },
        },
        {
          title: {
            fr: 'Cliquer pour ouvrir le PDF original côte à côte',
            en: 'Click to open the highlighted PDF side panel',
            zh: '点击胶囊在右侧分屏打开原页并高亮原文',
          },
          desc: {
            fr: 'Un clic ouvre la diapositive sur la droite avec les passages cités encadrés en jaune. Utilisez « Surlignage / PDF complet » en haut pour passer de la page annotée au document entier.',
            en: 'Clicking a badge opens the original page on the right with yellow passage highlights. Switch between Highlights and Full PDF at the top of the panel.',
            zh: '点击页码后右侧自动展开分屏阅读器，并用黄色边框标出对应段落；右上角可随时在「高亮模式 / 完整 PDF」间切换。',
          },
          screenshot: {
            src: '/guide/student-source-split.webp',
            caption: {
              fr: 'Affichage côte à côte : réponse à gauche, page originale surlignée à droite.',
              en: 'Split view: conversation on the left, highlighted original slide on the right.',
              zh: '分屏视图：左侧阅读解答，右侧直接核对黄色高亮的原版课件页。',
            },
            callouts: [
              { x: 46.0, y: 16.0, label: { fr: 'Cliquer n’importe quelle pastille p.xx (ou les Sources du cours en bas)', en: 'Click any inline p.xx badge or bottom Source chip', zh: '点击正文页码或文末来源列表中的任意页码' } },
              { x: 85.5, y: 3.9, label: { fr: 'Basculer entre Surlignage ciblé et PDF complet navigable', en: 'Toggle between Highlighted page and browsable Full PDF', zh: '切换「黄色高亮页」或「完整 PDF 文档」浏览' } },
              { x: 78.0, y: 52.0, label: { fr: 'Passages et formules du cours encadrés directement sur l’original', en: 'Cited formulas and paragraphs boxed directly on the slide', zh: '被引用公式或段落在原图上的黄色定位框' } },
            ],
          },
        },
        {
          title: {
            fr: 'Consulter les cartes de diapositives affichées sous la réponse',
            en: 'Browse course slide cards shown inline',
            zh: '直接浏览回答下方附带的课件原页大图',
          },
          desc: {
            fr: 'Quand un schéma ou un graphe du cours aide à comprendre, l’assistant affiche directement la diapositive clé sous sa réponse, suivie de toutes les pages sources cliquables.',
            en: 'When a slide diagram helps explain the concept, the assistant embeds the key slide card directly above the Sources bar — click it to zoom into the side panel.',
            zh: '遇到包含关键示意图、莫尔圆或公式推导的知识点时，助教会在回答下方直接嵌入课件原页卡片，点击同样可打开分屏。',
          },
          screenshot: {
            src: '/guide/student-shown-pages.webp',
            caption: {
              fr: 'Section « Extraits du cours » affichant la diapositive illustrée et les Sources du cours.',
              en: 'Inline slide card ("Extraits du cours") above clickable page sources.',
              zh: '「Extraits du cours」直接贴出核心讲义原图，下方附带可点击页码条。',
            },
            callouts: [
              { x: 49.4, y: 25.0, label: { fr: 'Carte de diapositive clé tirée du cours (cliquable pour zoomer)', en: 'Key course slide card shown inline (click to inspect)', zh: '助教主动展示的关键讲义原页图（点击可放大/分屏）' } },
              { x: 48.9, y: 53.5, label: { fr: 'Liste récapitulative de toutes les pages citées dans la réponse', en: 'Summary row of all course pages cited in the answer', zh: '本条回答引用的全部页码汇总按钮' } },
            ],
          },
        },
      ],
      warning: {
        fr: 'Seules les phrases accompagnées d’une pastille p.xx s’appuient directement sur un passage lu du cours. Gardez un œil critique sur les remarques générales sans pastille.',
        en: 'Only statements marked with a p.xx badge come directly from your course PDFs. Double-check any unmarked general explanation.',
        zh: '只有带 `p.xx` 页码标记的内容才直接出自课程讲义；未标出处的一般性补充说明请对照课件核对。',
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
        fr: 'Joignez votre code, une capture d’énoncé ou activez recherche web, Python navigateur et recherche approfondie selon votre TP.',
        en: 'Attach source files, screenshots, or earlier documents, and toggle Web Search, Browser Python, or Deep Research.',
        zh: '在输入框左下角点击「+」上传截图/代码、关联旧对话或课件，并按需开关联网、浏览器运行代码与深度研究。',
      },
      visual: 'studentTools',
      steps: [
        {
          title: {
            fr: 'Joindre des fichiers ou activer un outil pour votre question',
            en: 'Attach files or toggle tools in the "+" menu',
            zh: '打开「+」菜单添加附件或切换工具开关',
          },
          desc: {
            fr: 'Cliquez sur « + » dans la barre de saisie (ou glissez-déposez un fichier). Les interrupteurs visibles s’adaptent automatiquement aux autorisations choisies par votre enseignant pour ce TP.',
            en: 'Click "+" in the composer (or drag & drop a file directly). Only the tools allowed by your teacher for this lab are active.',
            zh: '点击左下角「+」或直接把题目截图/代码文件拖入输入框；下方工具开关会自动显示该 TP 老师允许使用的功能。',
          },
          screenshot: {
            src: '/guide/student-tools-menu.webp',
            caption: {
              fr: 'Menu « + » ouvert : pièces jointes en haut, interrupteurs d’outils dessous.',
              en: 'Open "+" menu: attachments on top and lab-permitted toggles below.',
              zh: '「+」工具菜单：上半部分传附件/截图/关联文档，下半部分切换功能开关。',
            },
            callouts: [
              { x: 30.8, y: 54.0, label: { fr: 'Envoyer un fichier, prendre une capture d’écran ou joindre un cours/fil', en: 'Upload a file, take a screenshot, or attach a course/session', zh: '上传本地文件、截取屏幕或引用历史对话/课件' } },
              { x: 56.8, y: 74.0, label: { fr: 'Activer selon le besoin : Recherche web, Python navigateur ou Recherche approfondie', en: 'Toggle Web search, Browser Python, or Deep research when needed', zh: '按需开启联网搜索、浏览器 Python 运行或深度研究模式' } },
              { x: 30.8, y: 91.1, label: { fr: 'Bouton « + » toujours accessible à gauche de la zone de texte', en: 'Always-accessible "+" button inside the composer', zh: '输入框左下角的「+」功能总入口' } },
            ],
          },
        },
        {
          title: {
            fr: 'Pendant un examen : comprendre le bandeau et les outils autorisés',
            en: 'During an exam: understand the banner and allowed tools',
            zh: '遇到考试模式时：看懂顶部横幅与可用工具范围',
          },
          desc: {
            fr: 'Quand l’enseignant active le Mode examen, un bandeau ambré s’affiche en haut : seuls les fichiers autorisés pour l’épreuve sont consultables et vos anciennes discussions sont temporairement masquées. Les outils du menu « + » sont fermés par défaut, sauf ceux explicitement autorisés par l’enseignant pour cet examen.',
            en: 'When your teacher turns on Exam Mode, an amber banner appears: only whitelisted exam files are accessible and earlier chats are hidden until the exam ends. Tools inside "+" default to locked unless explicitly allowed by your teacher for the test.',
            zh: '当任课老师开启「考试模式」后，页面顶部会出现黄色提醒条：你只能检索考场白名单课件，考前历史对话会暂时隐藏（考完恢复）；「+」里的工具默认锁定，仅老师在考前显式勾选放行的工具保持可用。',
          },
          screenshot: {
            src: '/guide/student-exam-banner.webp',
            caption: {
              fr: 'Bandeau Mode examen en haut et badge « Examen » dans la zone de saisie.',
              en: 'Exam Mode banner at the top and "Exam" indicator inside the composer.',
              zh: '考场界面：顶部考试模式提示条与输入框内的「Examen」状态标识。',
            },
            callouts: [
              { x: 60.3, y: 12.8, label: { fr: 'Indique le nombre de fichiers ouverts et le masquage temporaire de l’historique', en: 'Shows open exam files count and temporary hiding of prior chats', zh: '显示考场开放文件数，并提示考前对话暂时隐藏' } },
              { x: 42.5, y: 53.2, label: { fr: 'Badge « Examen » : ouvrez « + » pour voir quels outils restent autorisés', en: '"Exam" badge: open "+" to see which tools are allowed during the test', zh: '「Examen」标识：点左侧「+」可查看本场允许保留哪些工具' } },
            ],
          },
        },
      ],
    },

    {
      id: 'control',
      icon: 'settings',
      title: {
        fr: '4. Contrôles, mémoire personnelle et quotas',
        en: '4. Controls, memory & daily quotas',
        zh: '4. 对话控制、个人记忆与配额管理',
      },
      summary: {
        fr: 'Personnalisez votre profil d’apprentissage, contrôlez la mémoire entre séances et suivez vos compteurs de quota.',
        en: 'Personalize how the assistant explains things, control cross-session memory, and monitor your daily/weekly quotas.',
        zh: '随时中断/修改重问，在个人设置中定制讲解风格与记忆开关，并随时查看每日/每周剩余额度。',
      },
      visual: 'sessionControls',
      steps: [
        {
          title: {
            fr: 'Personnaliser les explications et gérer la mémoire',
            en: 'Customize learning preferences and memory',
            zh: '填写「关于我」并管理跨会话记忆',
          },
          desc: {
            fr: 'Ouvrez votre nom en bas à gauche › Paramètres › Personnalisation. Indiquez votre parcours ou vos préférences (« À propos de moi ») et décidez si l’assistant mémorise vos points bloquants entre séances (les règles du prof priment toujours).',
            en: 'Click your name (bottom left) › Settings › Personal. Describe how you prefer explanations ("About me") and toggle cross-session memory (teacher rules always take priority).',
            zh: '点击左下角头像 › 设置 › 个性化，写下你的专业背景与偏好的讲解方式，并可随时启用或关闭跨会话学习记忆（老师教学规则优先级始终更高）。',
          },
          screenshot: {
            src: '/guide/student-settings-personal.webp',
            caption: {
              fr: 'Paramètres › Personnalisation : champ « À propos de moi » et interrupteur Mémoire.',
              en: 'Settings › Personal: "About me" preferences and cross-session Memory toggle.',
              zh: '设置 → 个性化：「关于我」偏好文本框与「记忆」总开关。',
            },
            callouts: [
              { x: 56.9, y: 33.8, label: { fr: 'Décrire votre niveau ou comment vous aimez être guidé (500 car. max)', en: 'Share your background or preferred explanation style (up to 500 chars)', zh: '填写个人学习习惯（如“先看数值例子再推公式”，最多 500 字）' } },
              { x: 75.1, y: 52.9, label: { fr: 'Activer / désactiver la mémorisation des notions acquises par classe', en: 'Turn cross-session learning memory ON or OFF', zh: '一键开关跨对话记录学习薄弱点与偏好' } },
            ],
          },
        },
        {
          title: {
            fr: 'Suivre votre quota quotidien/hebdomadaire et demander une recharge',
            en: 'Track daily/weekly quotas and request a refill',
            zh: '查看每日与每周使用配额并申请重置',
          },
          desc: {
            fr: 'Les deux jauges en bas à gauche (ou dans Paramètres › Utilisation) affichent votre consommation restante et l’heure exacte de réinitialisation. Si vous atteignez 100 %, un bouton permet d’avertir votre enseignant en un clic.',
            en: 'The sidebar bars (or Settings › Usage) show remaining daily and weekly allowance plus exact reset times. When you reach 100%, click the button to request a refill from your teacher.',
            zh: '左下角与「设置 → 使用量」会展示当日和本周剩余额度及精确重置倒计时；额度用完时可直接一键向任课老师发送充值申请。',
          },
          screenshot: {
            src: '/guide/student-settings-usage.webp',
            caption: {
              fr: 'Paramètres › Utilisation : barres jour/semaine et délais de remise à zéro.',
              en: 'Settings › Usage: daily and weekly quota meters with reset timers.',
              zh: '设置 → 使用量：清晰展示当日与本周配额进度条及清零倒计时。',
            },
            callouts: [
              { x: 55.0, y: 27.0, label: { fr: 'Jauge du quota quotidien et heure de réinitialisation à minuit', en: 'Daily quota meter and midnight reset countdown', zh: '当日额度进度条与午夜清零提示' } },
              { x: 55.0, y: 40.0, label: { fr: 'Jauge hebdomadaire (remise à zéro chaque lundi) + bouton de demande si bloqué', en: 'Weekly quota meter (resets Monday) + refill request button when full', zh: '每周额度（周一清零），额度耗尽时此处会出现申请重置按钮' } },
            ],
          },
        },
      ],
    },
  ],
};

/** Resolve localized text entry ({ fr, en, zh }) for the current UI language. */
export function pickLang(entry, lang) {
  if (entry == null) return '';
  if (typeof entry === 'string') return entry;
  return entry[lang] ?? entry.fr ?? entry.en ?? entry.zh ?? '';
}
