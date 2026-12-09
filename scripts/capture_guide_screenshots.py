"""Capture clean real-UI screenshots from local dev (http://127.0.0.1:8080)
for the built-in Help Center Guide (frontend/public/guide/*.png).

Run with:
    .venv/bin/python scripts/capture_guide_screenshots.py
"""
from __future__ import annotations

import asyncio
import json
import subprocess
from pathlib import Path
from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8080"
OUT_DIR = Path(__file__).resolve().parents[1] / "frontend" / "public" / "guide"


def mint_auth(username: str) -> dict:
    """Mint a short-lived dev JWT + user payload via edullm-backend (no password changes)."""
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


async def login_context(browser, username: str, lang: str = "fr-FR"):
    auth = mint_auth(username)
    ctx = await browser.new_context(
        viewport={"width": 1280, "height": 760},
        device_scale_factor=2,
        locale=lang,
    )
    page = await ctx.new_page()
    await page.goto(BASE + "/login", wait_until="domcontentloaded")
    await page.evaluate(
        """({auth}) => {
            localStorage.setItem('edu_llm_token', auth.token);
            localStorage.setItem('edullm_theme', 'light');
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


async def capture_student(browser):
    ctx, page, _ = await login_context(browser, "student2", lang="fr-FR")
    await page.goto(BASE + "/chat", wait_until="networkidle")
    await page.wait_for_timeout(1200)
    await dismiss_tour(page)

    # Select MECA511 lab in sidebar if visible, then pick a rich cited session
    meca = page.get_by_text("MECA511", exact=False)
    if await meca.count():
        await meca.first.click()
        await page.wait_for_timeout(1000)

    # Open sidebar history items until one has citation pills (p.xx)
    nav_buttons = page.locator("nav button")
    found_cite = False
    for i in range(min(await nav_buttons.count(), 25)):
        txt = (await nav_buttons.nth(i).inner_text()).strip()
        if not txt or len(txt) < 5 or any(k in txt.lower() for k in ("nouvelle", "rechercher", "rejoindre", "meca", "student", "quitter", "param")):
            continue
        try:
            await nav_buttons.nth(i).click(timeout=1500)
            await page.wait_for_timeout(1000)
            cites = page.locator("main button").filter(has_text="p.")
            if await cites.count() >= 2:
                found_cite = True
                break
        except Exception:
            continue

    if found_cite:
        cites = page.locator("main button").filter(has_text="p.")
        await cites.first.click()
        await page.wait_for_timeout(1600)
        await page.screenshot(path=str(OUT_DIR / "student-source-split.png"))
        print("Saved student-source-split.png")
        # Close source panel
        await page.keyboard.press("Escape")
        await page.wait_for_timeout(400)
        close_btn = page.locator("aside button[aria-label*='Fermer'], aside button[aria-label*='Close']")
        if await close_btn.count():
            await close_btn.last.click()
            await page.wait_for_timeout(400)

    # Open '+' menu in composer
    plus_btn = page.locator("[data-tour='plus']")
    if await plus_btn.count():
        await plus_btn.first.click()
        await page.wait_for_timeout(500)
        await page.screenshot(path=str(OUT_DIR / "student-tools-menu.png"))
        print("Saved student-tools-menu.png")

    await ctx.close()


async def capture_teacher(browser):
    ctx, page, _ = await login_context(browser, "teacher", lang="fr-FR")
    await page.goto(BASE + "/teacher", wait_until="networkidle")
    await page.wait_for_timeout(1200)
    await dismiss_tour(page)

    # Select Informatique (agent) -> MECA511 lab or class
    cls_btn = page.get_by_text("Informatique (agent)", exact=False)
    if await cls_btn.count():
        await cls_btn.first.click()
        await page.wait_for_timeout(900)

    # Capture Settings tab (feature switches + exam mode)
    settings_tab = page.get_by_role("button", name="Paramètres").or_(page.get_by_role("button", name="Settings"))
    if await settings_tab.count():
        await settings_tab.first.click()
        await page.wait_for_timeout(800)
        await page.screenshot(path=str(OUT_DIR / "teacher-settings.png"))
        print("Saved teacher-settings.png")

    # Capture Rules tab
    rules_tab = page.get_by_role("button", name="Règles").or_(page.get_by_role("button", name="Rules"))
    if await rules_tab.count():
        await rules_tab.first.click()
        await page.wait_for_timeout(800)
        await page.screenshot(path=str(OUT_DIR / "teacher-rules.png"))
        print("Saved teacher-rules.png")

    # Capture Documents / Fichiers tab
    docs_tab = page.get_by_role("button", name="Fichiers").or_(page.get_by_role("button", name="Documents"))
    if await docs_tab.count():
        await docs_tab.first.click()
        await page.wait_for_timeout(1200)
        await page.screenshot(path=str(OUT_DIR / "teacher-documents.png"))
        print("Saved teacher-documents.png")

    await ctx.close()


async def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        await capture_student(browser)
        await capture_teacher(browser)
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
