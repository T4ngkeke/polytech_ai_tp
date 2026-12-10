"""Capture clean real-UI screenshots from local dev (http://127.0.0.1:8080)
for the built-in Help Center Guide (frontend/public/guide/*.webp) and compute
exact callout marker percentage coordinates via Playwright bounding boxes.

Read-only with respect to the database:
- Never mutates DB records or calls the live LLM.
- Uses an in-memory DOM text-node sanitizer to replace dev test artifacts.
- Uses Playwright page.route() only in browser memory for exam-mode and
  test-drive preview states.

Run with:
    .venv/bin/python scripts/capture_guide_screenshots.py
"""
from __future__ import annotations

import asyncio
import json
import subprocess
import tempfile
from pathlib import Path
from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8080"
ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "frontend" / "public" / "guide"
CALLOUTS_OUT = Path("/home/spark-1/.gemini/antigravity/brain/fcc0c967-4702-48d3-9bb2-1b1bd6181edb/scratch/guide_callouts.json")

VIEWPORT = {"width": 1280, "height": 740}

REPLACEMENTS = [
    ["MECA511 (savant test)", "MECA511 — Résistance des matériaux"],
    ["test_upload_doc", "Systèmes & Réseaux"],
    ["test_upload", "Mécanique L3"],
    ["Informatique (agent)", "Informatique L3"],
    ["Programmation C (simulation)", "Programmation C"],
    ["TP agent", "TP1 — Requêtes SQL"],
    ["examen algo 2027", "Algorithmique — Examen"],
    ["algo 2024", "Algorithmique L2"],
    ["student2", "camille.martin"],
    ["student1", "lucas.bernard"],
    ["student3", "ines.moreau"],
    ["loadtest-1", "emma.laurent"],
    ["loadtest-2", "thomas.petit"],
    ["loadtest-3", "chloe.dubois"],
    ["loadtest-4", "nathan.leroy"],
]


def mint_auth(username: str) -> dict:
    """Mint a short-lived dev JWT + user payload via edullm-backend (no DB write)."""
    code = f"""
import asyncio, json
from sqlalchemy import select
from backend.app.database import AsyncSessionLocal
from backend.app.models import User
from backend.app.auth import create_access_token

async def main():
    async with AsyncSessionLocal() as db:
        u = await db.scalar(select(User).where(User.username == {username!r}))
        tok = create_access_token(u.id)
        print(json.dumps({{
            "token": tok,
            "id": str(u.id),
            "username": u.username,
            "role": u.role.value,
        }}))
asyncio.run(main())
"""
    out = subprocess.check_output(
        ["docker", "exec", "-e", "PYTHONPATH=/app", "edullm-backend", "python3", "-c", code],
        text=True,
    )
    return json.loads(out.strip().splitlines()[-1])


def to_webp(png_path: Path, webp_path: Path) -> None:
    """Convert captured PNG to compressed crisp WebP using system python3 Pillow."""
    script = (
        "from PIL import Image; "
        f"im = Image.open({str(png_path)!r}); "
        f"im.save({str(webp_path)!r}, 'WEBP', quality=90, method=6)"
    )
    subprocess.run(["python3", "-c", script], check=True)


async def sanitize_dom(page) -> None:
    """Replace dev-only fixture names in DOM text nodes without altering React state."""
    await page.evaluate(
        """(pairs) => {
            const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
            const nodes = [];
            let cur;
            while ((cur = walker.nextNode())) nodes.push(cur);
            for (const n of nodes) {
                let s = n.nodeValue;
                if (!s) continue;
                if (s.trim() === '图片') {
                    n.nodeValue = s.replace('图片', 'TP2 — Contraintes');
                    continue;
                }
                let changed = false;
                for (const [src, dst] of pairs) {
                    if (s.includes(src)) {
                        s = s.split(src).join(dst);
                        changed = true;
                    }
                }
                if (changed) n.nodeValue = s;
            }
        }""",
        REPLACEMENTS,
    )
    await page.wait_for_timeout(120)


async def pct_box(locator, clip_rect=None, rx=0.5, ry=0.5):
    """Return rounded (x%, y%) within viewport or clip_rect for a target locator."""
    try:
        box = await locator.bounding_box(timeout=3000)
    except Exception:
        box = None
    if not box:
        return None
    px = box["x"] + box["width"] * rx
    py = box["y"] + box["height"] * ry
    ox = clip_rect["x"] if clip_rect else 0.0
    oy = clip_rect["y"] if clip_rect else 0.0
    w = clip_rect["width"] if clip_rect else float(VIEWPORT["width"])
    h = clip_rect["height"] if clip_rect else float(VIEWPORT["height"])
    return {
        "x": round(max(2.0, min(98.0, ((px - ox) / w) * 100.0)), 1),
        "y": round(max(2.0, min(98.0, ((py - oy) / h) * 100.0)), 1),
    }


async def save_shot(page, tmp_dir: Path, filename: str, clip=None) -> Path:
    await sanitize_dom(page)
    png_path = tmp_dir / f"{filename}.png"
    webp_path = OUT_DIR / f"{filename}.webp"
    await page.screenshot(path=str(png_path), clip=clip)
    to_webp(png_path, webp_path)
    print(f"Saved {webp_path.name} ({webp_path.stat().st_size // 1024} KB)")
    return webp_path


async def login_context(browser, username: str, lang: str = "fr-FR"):
    auth = mint_auth(username)
    short_lang = lang.split("-")[0]
    ctx = await browser.new_context(
        viewport=VIEWPORT,
        device_scale_factor=2,
        locale=lang,
    )
    page = await ctx.new_page()

    async def force_ui_lang(route):
        resp = await route.fetch()
        data = await resp.json()
        data["ui_language"] = short_lang
        await route.fulfill(status=resp.status, content_type="application/json", body=json.dumps(data))

    await page.route("**/api/auth/me", force_ui_lang)
    await page.goto(BASE + "/login", wait_until="domcontentloaded")
    await page.evaluate(
        """({auth}) => {
            localStorage.setItem('edu_llm_token', auth.token);
            localStorage.setItem('theme', 'light');
            document.documentElement.setAttribute('data-theme', 'light');
        }""",
        {"auth": auth},
    )
    return ctx, page, auth


async def dismiss_tour(page):
    for label in ("Passer", "Skip", "跳过"):
        btn = page.get_by_role("button", name=label)
        if await btn.count():
            await btn.first.click()
            await page.wait_for_timeout(300)


async def capture_teacher(browser, tmp_dir: Path, callouts: dict):
    ctx, page, _ = await login_context(browser, "teacher", lang="fr-FR")

    # Mock test-session creation in memory so opening Test drive never writes to DB
    await page.route(
        "**/api/teacher/labs/*/test-session",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps({"session_id": "guide-demo-test-session"}),
        ),
    )

    await page.goto(BASE + "/teacher", wait_until="networkidle")
    await page.wait_for_timeout(1200)
    await dismiss_tour(page)

    # 1) Select Informatique (agent) & keep it expanded for teacher-classes-sidebar.webp
    cls_row = page.locator("div[data-tour='classes'] [role='button'][aria-expanded]").filter(has_text="Informatique (agent)").first
    if await cls_row.count():
        await cls_row.scroll_into_view_if_needed()
        await cls_row.click()
        await page.wait_for_timeout(300)
        if await cls_row.get_attribute("aria-expanded") == "false":
            await cls_row.click()
        await page.wait_for_timeout(900)

    c1 = await pct_box(page.locator("#create-class-btn").first, rx=0.35, ry=0.5)
    c2 = await pct_box(page.get_by_text("F7E575", exact=False).first, rx=0.5, ry=0.5)
    c3 = await pct_box(page.locator("div[data-tour='classes'] button").filter(has_text="Ajouter un TP").last, rx=0.35, ry=0.5)
    callouts["teacher-classes-sidebar"] = [c for c in (c1, c2, c3) if c]
    await save_shot(page, tmp_dir, "teacher-classes-sidebar")

    # 2) Class Settings -> scroll to ClassFeatures for teacher-features-switches.webp
    settings_tab = page.get_by_role("button", name="Paramètres", exact=True).first
    await settings_tab.click()
    await page.wait_for_timeout(900)

    feat_section = page.locator("section", has=page.locator("#feat-server_code")).first
    await feat_section.scroll_into_view_if_needed()
    await page.wait_for_timeout(300)
    f1 = await pct_box(page.locator("label[for='feat-server_code']").first, rx=0.92, ry=0.5)
    f2 = await pct_box(page.locator("label[for='feat-code']").first, rx=0.92, ry=0.5)
    f3 = await pct_box(feat_section.locator("table").first, rx=0.5, ry=0.35)
    callouts["teacher-features-switches"] = [c for c in (f1, f2, f3) if c]
    await save_shot(page, tmp_dir, "teacher-features-switches")

    # 3) Analytics tab on Informatique (agent) -> teacher-analytics.webp
    analytics_tab = page.get_by_role("button", name="Analyse", exact=True).first
    await analytics_tab.click()
    await page.wait_for_timeout(1600)
    panel = page.locator("div.flex-1.overflow-y-auto.p-4").first
    a1 = await pct_box(panel.locator("div.grid").first, rx=0.25, ry=0.5)
    cards = panel.locator("div.grid").nth(1)
    a2 = await pct_box(cards, rx=0.25, ry=0.35)
    a3 = await pct_box(cards, rx=0.75, ry=0.35)
    callouts["teacher-analytics"] = [c for c in (a1, a2, a3) if c]
    await save_shot(page, tmp_dir, "teacher-analytics")

    # 4) Select TP agent lab under Informatique L3 (sanitize_dom already renamed text to TP1 — Requêtes SQL)
    lab_btn = page.get_by_text("TP1 — Requêtes SQL", exact=True).or_(page.get_by_text("TP agent", exact=True)).first
    await lab_btn.scroll_into_view_if_needed()
    await lab_btn.click()
    await page.wait_for_timeout(900)

    # Lab Settings -> teacher-lab-settings.webp
    await page.get_by_role("button", name="Paramètres", exact=True).first.click()
    await page.wait_for_timeout(900)
    l1 = await pct_box(page.get_by_role("button", name="Verrouiller", exact=True).first, rx=0.5, ry=0.5)
    l2 = await pct_box(panel.locator("select").first, rx=0.5, ry=0.5)
    callouts["teacher-lab-settings"] = [c for c in (l1, l2) if c]
    await save_shot(page, tmp_dir, "teacher-lab-settings")

    # 5) Lab Rules -> teacher-rules-lab.webp
    await page.get_by_role("button", name="Règles", exact=True).first.click()
    await page.wait_for_timeout(1000)
    r1 = await pct_box(panel.locator("div.rounded-xl, div.rounded-2xl").first, rx=0.35, ry=0.4)
    r2 = await pct_box(page.get_by_text("Règles prêtes à l'emploi", exact=False).first, rx=0.4, ry=0.5)
    check_btn = page.get_by_role("button", name="Vérifier", exact=False)
    r3 = await pct_box(check_btn.first, rx=0.5, ry=0.5) if await check_btn.count() else None
    callouts["teacher-rules-lab"] = [c for c in (r1, r2, r3) if c]
    await save_shot(page, tmp_dir, "teacher-rules-lab")

    # 6) Lab Documents list -> teacher-documents-list.webp
    await page.get_by_role("button", name="Fichiers", exact=True).first.click()
    await page.wait_for_timeout(1200)
    add_btn = page.get_by_role("button", name="Ajouter des PDF", exact=False).first
    d1 = await pct_box(add_btn, rx=0.5, ry=0.5)
    doc_row = panel.get_by_text("CoursInfoDeBase-2022_SQL.pdf", exact=False).first
    if not await doc_row.count():
        doc_row = panel.get_by_text(".pdf", exact=False).first
    d2 = await pct_box(doc_row, rx=0.3, ry=0.5)
    d3 = await pct_box(panel, rx=0.80, ry=0.56)
    callouts["teacher-documents-list"] = [c for c in (d1, d2, d3) if c]
    await save_shot(page, tmp_dir, "teacher-documents-list")

    # 7) Click a PDF row -> DocumentBlockEditor (pick Page 7 Clause SELECT) -> teacher-doc-editor.webp
    clickable_doc = panel.locator("button, div[role='button']").filter(has_text="CoursInfoDeBase-2022_SQL.pdf").first
    if not await clickable_doc.count():
        clickable_doc = panel.locator("button, div[role='button']").filter(has_text=".pdf").first
    if await clickable_doc.count():
        await clickable_doc.click()
        await page.wait_for_timeout(1800)
        p7 = panel.locator("nav button").nth(6)
        if await p7.count():
            await p7.click()
            await page.wait_for_timeout(1200)
        await panel.evaluate("el => { el.scrollTop = 90; }")
        await page.wait_for_timeout(200)
        e1 = await pct_box(panel.locator("select").first, rx=0.5, ry=0.5)
        e2 = await pct_box(panel.locator("nav").first, rx=0.5, ry=0.38)
        e3 = await pct_box(panel.locator("img").first, rx=0.5, ry=0.5) or await pct_box(panel, rx=0.72, ry=0.55)
        callouts["teacher-doc-editor"] = [c for c in (e1, e2, e3) if c]
        await save_shot(page, tmp_dir, "teacher-doc-editor")

    # 8) Lab Audit tab -> teacher-students-audit.webp
    await page.get_by_role("button", name="Audit", exact=True).first.click()
    await page.wait_for_timeout(1400)
    au1 = await pct_box(panel.get_by_role("button", name="Rapport IA", exact=False).or_(panel.get_by_role("button", name="Usage du cours", exact=False)).first, rx=0.5, ry=0.5)
    au2 = await pct_box(panel.get_by_role("button", name="Chercher une question", exact=False).first, rx=0.5, ry=0.5)
    au3 = await pct_box(panel.locator("button").filter(has_text="student").or_(panel.locator("button").filter(has_text="lucas")).first, rx=0.5, ry=0.5)
    callouts["teacher-students-audit"] = [c for c in (au1, au2, au3) if c]
    await save_shot(page, tmp_dir, "teacher-students-audit")

    # 9) Lab Essai (Test drive) -> teacher-testdrive.webp
    await page.get_by_role("button", name="Essai", exact=True).first.click()
    await page.wait_for_timeout(600)
    start_btn = page.get_by_role("button", name="Démarrer l'essai", exact=False).first
    if await start_btn.count():
        await start_btn.click()
        await page.wait_for_timeout(800)
        textarea = panel.locator("textarea").first
        if await textarea.count():
            await textarea.fill("Explique les jointures relationnelles avec les diapositives du cours.")
            await page.wait_for_timeout(200)
    t1 = await pct_box(page.get_by_role("button", name="Recommencer", exact=False).first, rx=0.5, ry=0.5)
    t2 = await pct_box(panel.locator("[data-tour='plus']").first, rx=0.5, ry=0.5)
    t3 = await pct_box(panel.locator("textarea").first, rx=0.4, ry=0.5)
    callouts["teacher-testdrive"] = [c for c in (t1, t2, t3) if c]
    await save_shot(page, tmp_dir, "teacher-testdrive")

    await ctx.close()

    # 10) Second clean teacher context with in-memory Exam Mode toggled ON -> teacher-exam-mode.webp
    ctx2, page2, _ = await login_context(browser, "teacher", lang="fr-FR")

    async def mock_classes(route):
        resp = await route.fetch()
        data = await resp.json()
        for c in data:
            if "Informatique" in (c.get("name") or ""):
                c["exam_mode"] = True
                c["exam_features"] = {
                    "upload": False,
                    "web": False,
                    "server_code": True,
                    "code": False,
                    "deep": False,
                }
        await route.fulfill(status=200, content_type="application/json", body=json.dumps(data))

    async def mock_exam_files(route):
        resp = await route.fetch()
        data = await resp.json()
        for i, f in enumerate(data):
            if i < 3:
                f["exam_allowed"] = True
        await route.fulfill(status=200, content_type="application/json", body=json.dumps(data))

    await page2.route("**/api/teacher/classes", mock_classes)
    await page2.route("**/api/teacher/classes/*/exam-files", mock_exam_files)
    await page2.goto(BASE + "/teacher", wait_until="networkidle")
    await page2.wait_for_timeout(1200)
    await dismiss_tour(page2)

    cls2 = page2.locator("div[data-tour='classes'] [role='button'][aria-expanded]").filter(has_text="Informatique (agent)").first
    if await cls2.count():
        await cls2.scroll_into_view_if_needed()
        await cls2.click()
        await page2.wait_for_timeout(300)
        if await cls2.get_attribute("aria-expanded") == "false":
            await cls2.click()
        await page2.wait_for_timeout(900)
    await page2.get_by_role("button", name="Paramètres", exact=True).first.click()
    await page2.wait_for_timeout(900)

    exam_section = page2.locator("div.flex-1.overflow-y-auto.p-4 section").first
    ex_box = await exam_section.bounding_box()
    ex_clip = None
    if ex_box:
        x = max(0, ex_box["x"] - 12)
        y = max(0, ex_box["y"] - 12)
        w = min(VIEWPORT["width"] - x, ex_box["width"] + 24)
        h = min(VIEWPORT["height"] - y, min(ex_box["height"] + 12, 650))
        ex_clip = {"x": x, "y": y, "width": w, "height": h}

    ex1 = await pct_box(exam_section.get_by_role("switch").first, clip_rect=ex_clip, rx=0.5, ry=0.5)
    ex2 = await pct_box(exam_section.get_by_role("button", name="Python IA", exact=False).first, clip_rect=ex_clip, rx=0.5, ry=0.5)
    ex3 = await pct_box(exam_section.locator("input[type='checkbox']").nth(1), clip_rect=ex_clip, rx=0.5, ry=0.5)
    callouts["teacher-exam-mode"] = [c for c in (ex1, ex2, ex3) if c]
    await save_shot(page2, tmp_dir, "teacher-exam-mode", clip=ex_clip)
    await ctx2.close()


async def capture_student(browser, tmp_dir: Path, callouts: dict):
    # Main student2 context (MECA511 sessions)
    ctx, page, _ = await login_context(browser, "student2", lang="fr-FR")
    await page.goto(BASE + "/chat", wait_until="networkidle")
    await page.wait_for_timeout(1200)
    await dismiss_tour(page)

    # CoursePicker is just above <nav aria-label="Conversations">
    picker = page.locator("div.pt-1 > div.relative > button").first
    picker_txt = (await picker.inner_text()).strip()
    if "MECA511" not in picker_txt:
        await picker.click()
        await page.wait_for_timeout(400)
        meca_opt = page.locator("div.pt-1 div.z-30 button").filter(has_text="MECA511").first
        if await meca_opt.count():
            await meca_opt.click()
            await page.wait_for_timeout(1000)

    # 1) Open "Résumé du torseur de cohésion"
    sess_btn = page.locator("nav button").filter(has_text="Résumé du torseur").first
    if await sess_btn.count():
        await sess_btn.click()
        await page.wait_for_timeout(1200)

    cites = page.locator("main button").filter(has_text="p.")
    if await cites.count() >= 2:
        target_cite = cites.nth(1)
        await target_cite.scroll_into_view_if_needed()
        await page.wait_for_timeout(300)

        # Hover citation -> student-citation-hover.webp
        await target_cite.hover()
        await page.wait_for_timeout(900)
        ch1 = await pct_box(target_cite, rx=0.5, ry=0.5)
        pop = page.locator("div[role='tooltip'], div.fixed.z-50, div.shadow-elevated").last
        ch2 = await pct_box(pop, rx=0.5, ry=0.4) or {"x": round(min(85.0, (ch1["x"] if ch1 else 55.0) + 14.0), 1), "y": round(max(12.0, (ch1["y"] if ch1 else 30.0) - 10.0), 1)}
        callouts["student-citation-hover"] = [c for c in (ch1, ch2) if c]
        await save_shot(page, tmp_dir, "student-citation-hover")

        # Click citation -> open split PDF SourcePanel -> student-source-split.webp
        await cites.first.click()
        await page.wait_for_timeout(1600)
        sp1 = await pct_box(cites.first, rx=0.5, ry=0.5)
        aside_panel = page.locator("aside").last
        sp2 = await pct_box(aside_panel.get_by_role("button", name="PDF complet").first, rx=0.5, ry=0.5)
        sp3 = await pct_box(aside_panel, rx=0.5, ry=0.52)
        callouts["student-source-split"] = [c for c in (sp1, sp2, sp3) if c]
        await save_shot(page, tmp_dir, "student-source-split")

        close_btn = page.locator("aside button[aria-label*='Fermer'], aside button[aria-label*='Close']")
        if await close_btn.count():
            await close_btn.last.click()
            await page.wait_for_timeout(400)

    # 2) Student '+' tools menu positioned cleanly ABOVE the bottom composer -> student-tools-menu.webp
    plus_btn = page.locator("[data-tour='plus']").first
    await plus_btn.click()
    await page.wait_for_timeout(500)
    tm1 = await pct_box(plus_btn, rx=0.5, ry=0.5)
    menu_items = page.get_by_text("Capture d'écran", exact=False).first
    tm2 = await pct_box(menu_items, rx=0.5, ry=0.5)
    deep_item = page.get_by_text("Recherche approfondie", exact=False).first
    tm3 = await pct_box(deep_item, rx=0.65, ry=0.5)
    callouts["student-tools-menu"] = [c for c in (tm1, tm2, tm3) if c]
    await save_shot(page, tmp_dir, "student-tools-menu")
    await page.keyboard.press("Escape")
    await page.wait_for_timeout(300)

    # 3) Join Class modal -> student-join-modal.webp
    await picker.click()
    await page.wait_for_timeout(400)
    join_opt = page.locator("div.pt-1 div.z-30 button").filter(has_text="Rejoindre").first
    if await join_opt.count():
        await join_opt.click()
        await page.wait_for_timeout(500)
        j1 = await pct_box(page.locator("#join-2").first, rx=0.5, ry=0.5)
        j2 = await pct_box(page.get_by_role("button", name="Rejoindre", exact=True).first, rx=0.5, ry=0.5)
        callouts["student-join-modal"] = [c for c in (j1, j2) if c]
        await save_shot(page, tmp_dir, "student-join-modal")
        await page.keyboard.press("Escape")
        await page.wait_for_timeout(350)

    # 4) Student Settings › Personal & Usage -> student-settings-personal.webp & student-settings-usage.webp
    user_btn = page.locator("[data-tour='help'] button").first
    await user_btn.click()
    await page.wait_for_timeout(350)
    settings_opt = page.locator("[data-tour='help'] button").filter(has_text="Paramètres").first
    await settings_opt.click()
    await page.wait_for_timeout(500)

    pers_btn = page.get_by_role("button", name="Personnalisation", exact=True).first
    if await pers_btn.count():
        await pers_btn.click()
        await page.wait_for_timeout(500)
        about = page.locator("#about-me").first
        await about.fill("Étudiant L3 Génie Mécanique — j'apprends mieux avec des exemples chiffrés avant la théorie.")
        await page.wait_for_timeout(150)
        p1 = await pct_box(about, rx=0.5, ry=0.5)
        mem_sw = page.get_by_role("switch").first
        p2 = await pct_box(mem_sw, rx=0.5, ry=0.5)
        callouts["student-settings-personal"] = [c for c in (p1, p2) if c]
        await save_shot(page, tmp_dir, "student-settings-personal")

    usage_btn = page.get_by_role("button", name="Utilisation", exact=True).first
    if await usage_btn.count():
        await usage_btn.click()
        await page.wait_for_timeout(500)
        dialog = page.locator("div[role='dialog']").first
        u1 = await pct_box(dialog, rx=0.55, ry=0.30)
        u2 = await pct_box(dialog, rx=0.55, ry=0.52)
        callouts["student-settings-usage"] = [c for c in (u1, u2) if c]
        await save_shot(page, tmp_dir, "student-settings-usage")

    # 4b) Open "Tracer le cercle de Mohr" -> clean ShownPages slide card (student-shown-pages.webp)
    await page.keyboard.press("Escape")
    await page.wait_for_timeout(300)
    mohr = page.locator("nav button").filter(has_text="Tracer le cercle de Mohr").first
    if await mohr.count():
        await mohr.click()
        await page.wait_for_timeout(1300)
        cards_area = page.locator("main img").first
        if await cards_area.count():
            await cards_area.scroll_into_view_if_needed()
            await page.wait_for_timeout(500)
            sh1 = await pct_box(cards_area, rx=0.5, ry=0.5)
            sh2 = await pct_box(page.locator("main").get_by_text("Sources", exact=False).first, rx=0.3, ry=0.5)
            callouts["student-shown-pages"] = [c for c in (sh1, sh2) if c]
            await save_shot(page, tmp_dir, "student-shown-pages")

    await ctx.close()

    # 5) Student1 context -> clarification chips!
    ctx_s1, page_s1, _ = await login_context(browser, "student1", lang="fr-FR")
    await page_s1.goto(BASE + "/chat", wait_until="networkidle")
    await page_s1.wait_for_timeout(1200)
    await dismiss_tour(page_s1)

    picker_s1 = page_s1.locator("div.pt-1 > div.relative > button").first
    clar_btn = page_s1.locator("nav button").filter(has_text="Aide sur les fichiers").first
    if not await clar_btn.count():
        await picker_s1.click()
        await page_s1.wait_for_timeout(400)
        tp_opt = page_s1.locator("div.pt-1 div.z-30 button").filter(has_text="TP agent").first
        if await tp_opt.count():
            await tp_opt.click()
            await page_s1.wait_for_timeout(1000)
        clar_btn = page_s1.locator("nav button").filter(has_text="Aide sur les fichiers").first
    if await clar_btn.count():
        await clar_btn.click()
        await page_s1.wait_for_timeout(1200)
        grp = page_s1.locator("main div[role='group']").first
        cl1 = await pct_box(picker_s1, rx=0.5, ry=0.5)
        cl2 = await pct_box(grp, rx=0.35, ry=0.5) or await pct_box(page_s1.locator("main").first, rx=0.5, ry=0.55)
        callouts["student-clarification"] = [c for c in (cl1, cl2) if c]
        await save_shot(page_s1, tmp_dir, "student-clarification")

    await ctx_s1.close()

    # 6) Exam mode student banner (in-memory page.route only) -> student-exam-banner.webp
    ctx_ex, page_ex, _ = await login_context(browser, "student2", lang="fr-FR")

    async def mock_student_classes(route):
        resp = await route.fetch()
        data = await resp.json()
        for c in data:
            c["exam_mode"] = True
            for lab in c.get("labs", []):
                lab["features"] = {
                    "upload": False,
                    "web": False,
                    "server_code": False,
                    "code": False,
                    "deep": False,
                }
        await route.fulfill(status=200, content_type="application/json", body=json.dumps(data))

    await page_ex.route("**/api/student/classes", mock_student_classes)
    await page_ex.goto(BASE + "/chat", wait_until="networkidle")
    await page_ex.wait_for_timeout(1200)
    await dismiss_tour(page_ex)
    banner = page_ex.locator("div[role='status']").first
    eb1 = await pct_box(banner, rx=0.5, ry=0.5) if await banner.count() else {"x": 58.0, "y": 5.5}
    eb2 = await pct_box(page_ex.locator("main textarea").first, rx=0.45, ry=0.5) if await page_ex.locator("main textarea").count() else None
    callouts["student-exam-banner"] = [c for c in (eb1, eb2) if c]
    await save_shot(page_ex, tmp_dir, "student-exam-banner")
    await ctx_ex.close()


async def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CALLOUTS_OUT.parent.mkdir(parents=True, exist_ok=True)
    callouts: dict = {}

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            await capture_teacher(browser, tmp_dir, callouts)
            await capture_student(browser, tmp_dir, callouts)
            await browser.close()

    CALLOUTS_OUT.write_text(json.dumps(callouts, indent=2, ensure_ascii=False))
    print("\nMeasured callouts written to:", CALLOUTS_OUT)
    print(json.dumps(callouts, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
