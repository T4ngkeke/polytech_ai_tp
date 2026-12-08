import { test } from 'node:test';
import assert from 'node:assert/strict';

import { changes, contextShare, fromConfig, payload, serverProblem, testState, toFields, usedFor } from './llmSettings.js';

// The release settings on 2026-11-19 (fake key): every chat slot written out
// explicitly with the main model's values, other keys empty.
const RELEASE = {
  base_url: 'http://m4-flashnext-v030:8000/v1', api_key: 'K', model: 'flash-next',
  agent_base_url: 'http://m4-flashnext-v030:8000/v1', agent_api_key: '', agent_model: 'flash-next',
  vlm_base_url: 'http://m4-flashnext-v030:8000/v1', vlm_api_key: '', vlm_model: 'flash-next',
  embedding_url: 'http://edullm-embeddings:8000/v1', embedding_api_key: '', embedding_model: 'BAAI/bge-m3',
  rerank_url: 'http://edullm-reranker:8000/rerank', rerank_api_key: '', rerank_model: 'Qwen/Qwen3-Reranker-0.6B',
  rerank_enabled: '', mineru_server_url: '', mineru_api_key: '', mineru_default_url: 'http://edullm-mineru-vlm:8000/v1',
  picture_captions: 'on', picture_caption_priority: '10', picture_caption_budget_seconds: '',
  agent_max_tool_calls: '', history_context_percent: '40', token_alpha: 0.2, token_beta: 1,
};

test('the release settings read as four servers, all features on the main model', () => {
  const st = fromConfig(RELEASE);
  assert.deepEqual(st.servers.map((s) => s.id), ['main', 'embed', 'rerank', 'pdf']);
  assert.deepEqual(st.use, { answers: 'main', vision: 'main' });
  assert.deepEqual(st.on, { vision: true, rerank: true, captions: true });
  assert.equal(st.key, 'K');
  assert.deepEqual(st.num, { picture_caption_priority: 10, history_context_percent: 40 });
  assert.equal(st.servers.find((s) => s.id === 'pdf').defaultUrl, 'http://edullm-mineru-vlm:8000/v1');
});

test('an unchanged page saves nothing that changes behaviour', () => {
  const body = payload(RELEASE, fromConfig(RELEASE));
  // Only the explicit copies of the main model are written as "same as main" (empty).
  assert.deepEqual(body, { agent_base_url: '', agent_model: '', vlm_base_url: '' });
  assert.deepEqual(changes(fromConfig(RELEASE), fromConfig(RELEASE)), []);
});

test('changing the main model also moves the features that use it', () => {
  const st = fromConfig(RELEASE);
  st.servers[0] = { ...st.servers[0], model: 'flash-next-2' };
  const f = toFields(st);
  assert.equal(f.model, 'flash-next-2');
  assert.equal(f.agent_model, '');          // student answers follow the main model
  assert.equal(f.vlm_model, 'flash-next-2'); // vision on: its model must be named
  assert.deepEqual(changes(fromConfig(RELEASE), st), ['Main model: model name']);
});

test('a second chat model for student answers is stored in the agent slot with its own key', () => {
  const st = fromConfig(RELEASE);
  st.servers.push({ id: 's2', kind: 'chat', name: 'Second chat model', url: 'https://other/v1', model: 'm2', ownKey: true, key: 'K2' });
  st.use.answers = 's2';
  const body = payload(RELEASE, st);
  assert.deepEqual([body.agent_base_url, body.agent_model, body.agent_api_key], ['https://other/v1', 'm2', 'K2']);
  // Read back, it is the same server again.
  const back = fromConfig({ ...RELEASE, ...body });
  assert.equal(back.use.answers, 's2');
  assert.deepEqual(usedFor(back, 's2'), ['student answers']);
  assert.deepEqual(usedFor(back, 'main'), ['image views']);
});

test('switches: vision off empties its model, the reranker keeps its address', () => {
  const st = fromConfig(RELEASE);
  st.on = { ...st.on, vision: false, rerank: false, captions: false };
  const body = payload(RELEASE, st);
  assert.equal(body.vlm_model, '');
  assert.equal(body.rerank_enabled, 'off');
  assert.equal(body.rerank_url, undefined);
  assert.equal(body.picture_captions, 'off');
  const back = fromConfig({ ...RELEASE, ...body });
  assert.deepEqual(back.on, { vision: false, rerank: false, captions: false });
  assert.equal(back.servers.find((s) => s.id === 'rerank').url, 'http://edullm-reranker:8000/rerank');
});

test('a key only differs from the shared one when the server has its own', () => {
  const stored = { ...RELEASE, embedding_api_key: 'K' };
  const st = fromConfig(stored);   // same as shared: not its own
  assert.equal(st.servers.find((s) => s.id === 'embed').ownKey, false);
  const own = fromConfig({ ...RELEASE, mineru_api_key: 'M' });
  assert.equal(own.servers.find((s) => s.id === 'pdf').ownKey, true);
  st.key = 'NEW';
  // The copy of the old shared key is emptied, so the embeddings follow the new key.
  assert.deepEqual(payload(stored, st), { agent_base_url: '', agent_model: '', vlm_base_url: '', api_key: 'NEW', embedding_api_key: '' });
});

test('numbers back to the default are stored empty', () => {
  const st = fromConfig(RELEASE);
  delete st.num.history_context_percent;
  st.num.agent_max_tool_calls = 20;
  const body = payload(RELEASE, st);
  assert.equal(body.history_context_percent, '');
  assert.equal(body.agent_max_tool_calls, '20');
  assert.deepEqual(changes(fromConfig(RELEASE), st), ['Chat history', 'Course tool calls']);
});

test('context shares and test results in words', () => {
  assert.deepEqual(contextShare(131072, 30), { tokens: 39321, chars: 117963 });
  assert.equal(testState({ status: 'refused' }).text, 'Key refused (401)');
  assert.equal(testState({ status: 'ok', max_model_len: 131072 }).text, 'Works · 128k');
  assert.equal(testState({ status: 'model_missing', served: ['flash-next'] }).text, 'Model not served — it has flash-next');
  assert.equal(testState({ status: 'unreachable' }).tone, 'warn');
});

test('the main model on its own server with its own key is saved and read back', () => {
  const st = fromConfig(RELEASE);
  st.servers[0] = { ...st.servers[0], url: 'https://llm.example/v1', model: 'mistral', ownKey: true, key: 'K_OWN' };
  const body = payload(RELEASE, st);
  // The shared key stays; the main model's key is stored apart.
  assert.equal(body.main_api_key, 'K_OWN');
  assert.equal(body.api_key, undefined);
  assert.equal(body.base_url, 'https://llm.example/v1');
  const saved = { ...RELEASE, main_api_key: '', ...body };
  const back = fromConfig(saved);
  assert.equal(back.key, 'K');
  assert.deepEqual([back.servers[0].ownKey, back.servers[0].key], [true, 'K_OWN']);
  // The features on the main model stay on it; the others keep the shared key.
  assert.deepEqual(back.use, { answers: 'main', vision: 'main' });
  assert.equal(back.servers.find((s) => s.id === 'embed').ownKey, false);
  assert.deepEqual(changes(fromConfig(saved), back), []);
  assert.deepEqual(payload(saved, back), {});
  // Turning it off stores the shared key again.
  back.servers[0] = { ...back.servers[0], ownKey: false };
  assert.equal(payload(saved, back).main_api_key, '');
});

test('a slot with no address of its own sends the main model key', () => {
  const c = { ...RELEASE, main_api_key: 'K_OWN', agent_base_url: '', agent_model: '', vlm_base_url: '', embedding_url: '' };
  const st = fromConfig(c);
  assert.deepEqual(st.use, { answers: 'main', vision: 'main' });
  const embed = st.servers.find((s) => s.id === 'embed');
  assert.deepEqual([embed.url, embed.ownKey, embed.key], [RELEASE.base_url, true, 'K_OWN']);
  // A slot with its own address and no key sends the shared key: another server than the main one.
  const other = fromConfig({ ...c, agent_base_url: RELEASE.base_url });
  assert.equal(other.use.answers, 'agent');
  assert.equal(other.servers.find((s) => s.id === 'agent').ownKey, false);
});

test('a server is not saved with an empty own key, or used with no address', () => {
  const st = fromConfig(RELEASE);
  assert.deepEqual(st.servers.map((s) => serverProblem(st, s)), ['', '', '', '']);
  st.servers[0] = { ...st.servers[0], ownKey: true, key: ' ' };
  assert.equal(serverProblem(st, st.servers[0]), 'key');
  const extra = { id: 'new-1', kind: 'chat', name: 'Second', url: '', model: '', ownKey: false, key: '' };
  st.servers.push(extra);
  assert.equal(serverProblem(st, extra), '');          // not used yet: dropped on save, as the page says
  st.use = { ...st.use, answers: 'new-1' };
  assert.equal(serverProblem(st, extra), 'url');
  // The PDF reader with no address uses the deployment's: that is fine.
  assert.equal(serverProblem(st, st.servers.find((s) => s.id === 'pdf')), '');
});

test('chat servers keep their names, and one that no feature uses stays in reserve', () => {
  const st = fromConfig(RELEASE);
  st.servers.splice(1, 0,
    { id: 'new-1', kind: 'chat', name: 'ILaaS', url: 'https://llm.example/v1', model: 'mistral', ownKey: true, key: 'K2' },
    { id: 'new-2', kind: 'chat', name: 'Spare', url: 'http://spare:8000/v1', model: 'small', ownKey: false, key: '' });
  st.use = { ...st.use, answers: 'new-1' };
  const saved = { ...RELEASE, ...payload(RELEASE, st) };
  assert.deepEqual(saved.chat_servers, [
    { id: 'new-1', name: 'ILaaS', url: 'https://llm.example/v1', model: 'mistral', key: 'K2' },
    { id: 'new-2', name: 'Spare', url: 'http://spare:8000/v1', model: 'small', key: '' },
  ]);
  const back = fromConfig(saved);
  assert.deepEqual(back.servers.map((s) => [s.id, s.name]),
    [['main', 'Main model'], ['new-1', 'ILaaS'], ['new-2', 'Spare'], ['embed', 'Embeddings'], ['rerank', 'Reranker'], ['pdf', 'PDF reader (MinerU)']]);
  assert.equal(back.use.answers, 'new-1');
  assert.deepEqual(changes(fromConfig(saved), back), []);
  assert.deepEqual(payload(saved, back), {});

  // Back to the main model: ILaaS stays, ready to be chosen again.
  back.use = { ...back.use, answers: 'main' };
  const saved2 = { ...saved, ...payload(saved, back) };
  assert.equal(saved2.agent_base_url, '');
  const back2 = fromConfig(saved2);
  assert.equal(back2.use.answers, 'main');
  assert.deepEqual(back2.servers.find((s) => s.id === 'new-1'), { id: 'new-1', kind: 'chat', name: 'ILaaS', url: 'https://llm.example/v1', model: 'mistral', ownKey: true, key: 'K2' });

  // Removed, it is gone after the save.
  back2.servers = back2.servers.filter((s) => s.id !== 'new-2');
  const saved3 = { ...saved2, ...payload(saved2, back2) };
  assert.deepEqual(saved3.chat_servers.map((s) => s.id), ['new-1']);
});

test('per-server reasoning and sampling parameters round-trip on main and reserve servers', () => {
  const st = fromConfig(RELEASE);
  st.servers[0] = { ...st.servers[0], params: { reasoning_effort: 'off', max_output_tokens: 8192, temperature: 0.7 } };
  st.servers.splice(1, 0, {
    id: 'qwen4', kind: 'chat', name: 'Qwen4', url: 'http://qwen4:8000/v1', model: 'qwen4-35b',
    ownKey: false, key: '',
    params: { reasoning_effort: 'high', max_output_tokens: 16384, temperature: 1, top_p: 0.95, top_k: 20, presence_penalty: 0 },
  });
  const body = payload(RELEASE, st);
  assert.deepEqual(body.main_params, { reasoning_effort: 'off', max_output_tokens: 8192, temperature: 0.7 });
  assert.equal(body.chat_servers[0].reasoning_effort, 'high');
  assert.equal(body.chat_servers[0].max_output_tokens, 16384);
  const saved = { ...RELEASE, ...body };
  const back = fromConfig(saved);
  assert.equal(back.servers[0].params.reasoning_effort, 'off');
  assert.equal(back.servers[1].params.reasoning_effort, 'high');
  assert.equal(back.servers[1].params.max_output_tokens, 16384);
  assert.deepEqual(changes(fromConfig(saved), back), []);
  assert.deepEqual(payload(saved, back), {});
});

test('settings saved before the list existed still show their servers', () => {
  // A separate answer model in the slot, no chat_servers stored yet.
  const st = fromConfig({ ...RELEASE, agent_base_url: 'http://a:8000/v1', agent_model: 'a' });
  assert.equal(st.use.answers, 'agent');
  assert.equal(st.servers.find((s) => s.id === 'agent').name, 'Answer model');
});
