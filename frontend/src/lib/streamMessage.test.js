import { test } from 'node:test';
import assert from 'node:assert/strict';

import { applyToMessage } from './streamMessage.js';

test('a draft grows, is withdrawn, and the checked answer replaces it', () => {
  let m = { id: 'a', sender: 'llm', content: '' };
  m = applyToMessage(m, { type: 'draft', text: 'Je ' });
  m = applyToMessage(m, { type: 'draft', text: 'regarde' });
  assert.equal(m.draft, 'Je regarde');
  m = applyToMessage(m, { type: 'draft_reset' });
  assert.equal(m.draft, '');
  assert.equal(m.draft_revised, true);
  m = applyToMessage(m, { type: 'draft', text: 'Vin3 [E1]' });
  assert.equal(m.draft_revised, false);
  m = applyToMessage(m, { type: 'token', text: 'Vin3 [E1].' });
  assert.deepEqual([m.content, m.draft, m.draft_revised], ['Vin3 [E1].', '', false]);
});

test('citations and a question back are kept; other actions change nothing', () => {
  const m = { id: 'a', sender: 'llm', content: 'Quel cours ?' };
  const clarification = { question: 'Quel cours ?', options: ['SQL', 'Graphes'] };
  assert.deepEqual(applyToMessage(m, { type: 'clarification', clarification }).clarification, clarification);
  assert.deepEqual(applyToMessage(m, { type: 'citations', citations: [] }).citations, []);
  assert.equal(applyToMessage(m, { type: 'title', title: 'x' }), m);
});

test('the process line keeps phases (no repeat), steps and Python runs', () => {
  let m = { id: 'a', sender: 'llm', content: '' };
  m = applyToMessage(m, { type: 'status', phase: 'finding' });
  m = applyToMessage(m, { type: 'status', phase: 'finding' });
  m = applyToMessage(m, { type: 'status', phase: 'reading' });
  assert.deepEqual(m.phases, ['finding', 'reading']);
  m = applyToMessage(m, { type: 'step', step: { tool: 'search', query: 'cas de base', count: 3 } });
  assert.equal(m.steps.length, 1);
  m = applyToMessage(m, { type: 'code', id: 'r1', code: 'print(1)' });
  assert.equal(m.live_runs[0].status, 'loading');
  m = applyToMessage(m, { type: 'code_phase', id: 'r1', phase: 'running' });
  assert.equal(m.live_runs[0].status, 'running');
  m = applyToMessage(m, { type: 'code_output', id: 'r1', output: { status: 'ok', stdout: '1\n' } });
  assert.deepEqual(m.live_runs, [{ id: 'r1', code: 'print(1)', status: 'ok', stdout: '1\n', where: 'browser' }]);
  // A server run starts as running, and says where it ran.
  const s = applyToMessage({ id: 'b', sender: 'llm', content: '' }, { type: 'code', id: 'r2', code: 'x', server: true });
  assert.deepEqual(s.live_runs, [{ id: 'r2', code: 'x', status: 'running', where: 'server' }]);
  m = applyToMessage(m, { type: 'done', courseUse: 'none', webSources: null, codeRuns: null, at: 5 });
  assert.equal(m.course_use, 'none');
  assert.deepEqual(applyToMessage(m, { type: 'follow_ups', followUps: ['Et ensuite ?'] }).follow_ups, ['Et ensuite ?']);
});
