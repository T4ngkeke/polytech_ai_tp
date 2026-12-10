import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { GUIDE_UI, GUIDES, pickLang } from './guideContent.js';

const LANGS = ['fr', 'en', 'zh'];
const PUBLIC_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../../public');

function checkScreenshot(role, ctxLabel, screenshot) {
  assert.ok(screenshot.src.startsWith('/guide/') && screenshot.src.endsWith('.webp'), `${role}.${ctxLabel}: expected .webp screenshot path, got ${screenshot.src}`);
  const diskPath = path.join(PUBLIC_DIR, screenshot.src.replace(/^\//, ''));
  assert.ok(fs.existsSync(diskPath), `${role}.${ctxLabel}: screenshot missing on disk at ${diskPath}`);
  assert.ok(fs.statSync(diskPath).size > 1024, `${role}.${ctxLabel}: screenshot file too small (${diskPath})`);
  for (const lang of LANGS) {
    assert.ok(pickLang(screenshot.caption, lang).trim().length > 0, `missing caption ${role}.${ctxLabel}.${lang}`);
  }
  assert.ok(Array.isArray(screenshot.callouts) && screenshot.callouts.length >= 2, `${role}.${ctxLabel}: expected >= 2 callouts`);
  for (let i = 0; i < screenshot.callouts.length; i += 1) {
    const c = screenshot.callouts[i];
    assert.equal(typeof c.x, 'number', `${role}.${ctxLabel} callout ${i}.x must be a number`);
    assert.equal(typeof c.y, 'number', `${role}.${ctxLabel} callout ${i}.y must be a number`);
    assert.ok(c.x >= 0 && c.x <= 100, `${role}.${ctxLabel} callout ${i}.x out of bounds: ${c.x}`);
    assert.ok(c.y >= 0 && c.y <= 100, `${role}.${ctxLabel} callout ${i}.y out of bounds: ${c.y}`);
    for (const lang of LANGS) {
      assert.ok(pickLang(c.label, lang).trim().length > 0, `missing callout label ${role}.${ctxLabel}[${i}].${lang}`);
    }
  }
}

test('GUIDE_UI provides every label in fr, en, and zh', () => {
  const keys = Object.keys(GUIDE_UI.fr);
  assert.ok(keys.length >= 10);
  for (const lang of LANGS) {
    for (const key of keys) {
      assert.equal(typeof GUIDE_UI[lang]?.[key], 'string', `missing GUIDE_UI.${lang}.${key}`);
      assert.ok(GUIDE_UI[lang][key].trim().length > 0, `empty GUIDE_UI.${lang}.${key}`);
    }
  }
});

test('teacher and student guides have complete trilingual steps and valid on-disk WebP screenshots', () => {
  assert.ok(GUIDES.teacher.length >= 6);
  assert.ok(GUIDES.student.length >= 4);
  const allShots = new Set();

  for (const role of ['teacher', 'student']) {
    const ids = new Set();
    for (const sec of GUIDES[role]) {
      assert.ok(sec.id && !ids.has(sec.id), `duplicate or empty section id in ${role}`);
      ids.add(sec.id);
      assert.ok(sec.icon, `missing icon in ${role}.${sec.id}`);
      assert.ok(Array.isArray(sec.steps) && sec.steps.length > 0, `expected non-empty steps in ${role}.${sec.id}`);

      for (const lang of LANGS) {
        assert.ok(pickLang(sec.title, lang).trim().length > 0, `missing title ${role}.${sec.id}.${lang}`);
        assert.ok(pickLang(sec.summary, lang).trim().length > 0, `missing summary ${role}.${sec.id}.${lang}`);
      }

      sec.steps.forEach((step, idx) => {
        const label = `${sec.id}.step[${idx}]`;
        for (const lang of LANGS) {
          assert.ok(pickLang(step.title, lang).trim().length > 0, `missing title ${role}.${label}.${lang}`);
          const hasDesc = pickLang(step.desc, lang).trim().length > 0;
          const hasBullets = Array.isArray(step.bullets?.[lang]) && step.bullets[lang].length > 0;
          assert.ok(hasDesc || hasBullets, `missing desc/bullets in ${role}.${label}.${lang}`);
        }
        assert.ok(step.screenshot, `missing screenshot in ${role}.${label}`);
        checkScreenshot(role, label, step.screenshot);
        allShots.add(step.screenshot.src);
      });
    }
  }

  assert.equal(allShots.size, 19, `expected all 19 captured guide screenshots to be wired, found ${allShots.size}`);
});

test('pickLang falls back cleanly for unknown language codes', () => {
  const entry = { fr: 'Bonjour', en: 'Hello', zh: '你好' };
  assert.equal(pickLang(entry, 'zh'), '你好');
  assert.equal(pickLang(entry, 'de'), 'Bonjour');
  assert.equal(pickLang('plain', 'en'), 'plain');
  assert.equal(pickLang(null, 'fr'), '');
});
