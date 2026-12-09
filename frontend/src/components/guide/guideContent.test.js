import test from 'node:test';
import assert from 'node:assert/strict';
import { GUIDE_UI, GUIDES, pickLang } from './guideContent.js';

const LANGS = ['fr', 'en', 'zh'];

test('GUIDE_UI provides every label in fr, en, and zh', () => {
  const keys = Object.keys(GUIDE_UI.fr);
  assert.ok(keys.length >= 8);
  for (const lang of LANGS) {
    for (const key of keys) {
      assert.equal(typeof GUIDE_UI[lang]?.[key], 'string', `missing GUIDE_UI.${lang}.${key}`);
      assert.ok(GUIDE_UI[lang][key].trim().length > 0, `empty GUIDE_UI.${lang}.${key}`);
    }
  }
});

test('teacher and student guides have complete trilingual sections', () => {
  assert.ok(GUIDES.teacher.length >= 6);
  assert.ok(GUIDES.student.length >= 4);
  for (const role of ['teacher', 'student']) {
    const ids = new Set();
    for (const sec of GUIDES[role]) {
      assert.ok(sec.id && !ids.has(sec.id), `duplicate or empty section id in ${role}`);
      ids.add(sec.id);
      assert.ok(sec.icon, `missing icon in ${role}.${sec.id}`);
      for (const lang of LANGS) {
        assert.ok(pickLang(sec.title, lang).trim().length > 0, `missing title ${role}.${sec.id}.${lang}`);
        assert.ok(pickLang(sec.summary, lang).trim().length > 0, `missing summary ${role}.${sec.id}.${lang}`);
        const hasBody = (Array.isArray(sec.paragraphs?.[lang]) && sec.paragraphs[lang].length > 0)
          || (Array.isArray(sec.bullets?.[lang]) && sec.bullets[lang].length > 0);
        assert.ok(hasBody, `missing body in ${role}.${sec.id}.${lang}`);
        if (sec.screenshot) {
          assert.ok(pickLang(sec.screenshot.caption, lang).trim().length > 0, `missing caption ${role}.${sec.id}.${lang}`);
        }
      }
    }
  }
});

test('pickLang falls back cleanly for unknown language codes', () => {
  const entry = { fr: 'Bonjour', en: 'Hello', zh: '你好' };
  assert.equal(pickLang(entry, 'zh'), '你好');
  assert.equal(pickLang(entry, 'de'), 'Bonjour');
  assert.equal(pickLang('plain', 'en'), 'plain');
  assert.equal(pickLang(null, 'fr'), '');
});
