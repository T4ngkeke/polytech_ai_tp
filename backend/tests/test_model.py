"""Unit tests for backend/app/agent/model.py (per-server Endpoint params,
reasoning_effort vs legacy enable_thinking, LIGHT_PURPOSES, normalize_latex).
"""
from types import SimpleNamespace

import pytest

from backend.app.agent.model import GREEDY, ResearchModel, endpoint_sampling, normalize_latex
from backend.app.services.model_routing import Endpoint


def _fake_response(content='ok'):
    msg = SimpleNamespace(content=content, tool_calls=[])
    usage = SimpleNamespace(prompt_tokens=10, completion_tokens=5)
    return SimpleNamespace(choices=[SimpleNamespace(message=msg)], model='m', usage=usage)


class _FakeClient:
    def __init__(self, reply_text='ok'):
        self.calls = []
        self.reply_text = reply_text
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    async def _create(self, **kwargs):
        self.calls.append(kwargs)
        return _fake_response(self.reply_text)


def test_normalize_latex_converts_prose_delimiters_and_leaves_code_alone():
    raw = r'Inline \(x^2 + 1\) and display \[a = b\] but `\(code\)` and ```python\n\[stay\]\n```'
    out = normalize_latex(raw)
    assert '$x^2 + 1$' in out
    assert '\n$$\na = b\n$$\n' in out
    assert r'`\(code\)`' in out
    assert r'\[stay\]' in out


def test_endpoint_sampling_applies_overrides_and_omits_top_k_zero():
    ep = Endpoint('http://m/v1', '', 'm', temperature=1.0, top_p=0.95, top_k=0, presence_penalty=0.2)
    s = endpoint_sampling(ep)
    assert s == {'temperature': 1.0, 'top_p': 0.95, 'presence_penalty': 0.2}
    assert 'top_k' not in s


@pytest.mark.asyncio
async def test_legacy_endpoint_sends_enable_thinking_false_and_respects_max_output(monkeypatch):
    fake = _FakeClient()
    ep = Endpoint('http://m/v1', '', 'flash-next', reasoning_effort='off', max_output_tokens=8192)
    model = ResearchModel(ep)
    monkeypatch.setattr(model, '_client', fake, raising=False)
    monkeypatch.setattr(ResearchModel, 'client', property(lambda self: fake))

    await model([{'role': 'user', 'content': 'hi'}], 2048, 30, purpose='agent')
    req = fake.calls[0]
    assert req['max_tokens'] == 8192
    assert req['extra_body'] == {'chat_template_kwargs': {'enable_thinking': False}, 'top_k': 20}
    assert req['temperature'] == 0.7

    # Utility calls keep their small max_output and deterministic temperature=0.
    await model([{'role': 'user', 'content': 'hi'}], 16, 15, purpose='answer_language')
    util = fake.calls[1]
    assert util['max_tokens'] == 16
    assert util['temperature'] == 0.0
    assert util['extra_body'] == {'chat_template_kwargs': {'enable_thinking': False}}


@pytest.mark.asyncio
async def test_reasoning_effort_endpoint_switches_light_purposes_to_none_and_temp_zero(monkeypatch):
    fake = _FakeClient(r'Result: \(G(2) = 3\)')
    ep = Endpoint(
        'http://m/v1', '', 'qwen4-35b',
        reasoning_effort='high', max_output_tokens=16384,
        temperature=1.0, top_p=0.95, top_k=20, presence_penalty=0.0,
    )
    model = ResearchModel(ep)
    monkeypatch.setattr(ResearchModel, 'client', property(lambda self: fake))

    reply = await model([{'role': 'user', 'content': 'solve'}], 8192, 60, purpose='agent')
    assert reply.content == 'Result: $G(2) = 3$'
    req = fake.calls[0]
    assert req['max_tokens'] == 16384
    assert req['temperature'] == 1.0 and req['top_p'] == 0.95 and req['presence_penalty'] == 0.0
    assert req['extra_body'] == {'reasoning_effort': 'high', 'top_k': 20}

    for purpose in ('answer_language', 'retrieval_gate'):
        await model([{'role': 'user', 'content': 'check'}], 16, 15, purpose=purpose)
        u = fake.calls[-1]
        assert u['max_tokens'] == 768
        assert u['temperature'] == 0.0
        assert u['extra_body'] == {'reasoning_effort': 'low'}

    for purpose in ('answer_check', 'context_compaction',
                    'title', 'follow_ups', 'memory_review', 'rule_check', 'picture_caption'):
        await model([{'role': 'user', 'content': 'check'}], 16, 15, purpose=purpose)
        u = fake.calls[-1]
        assert u['max_tokens'] == 16
        assert u['temperature'] == 0.0
        assert u['extra_body'] == {'reasoning_effort': 'none'}

    # When the server itself is configured as reasoning_effort='none', gates stay 'none'.
    none_model = ResearchModel(Endpoint('http://m/v1', '', 'qwen4-35b', reasoning_effort='none'))
    monkeypatch.setattr(ResearchModel, 'client', property(lambda self: fake))
    await none_model([{'role': 'user', 'content': 'check'}], 16, 15, purpose='answer_language')
    u = fake.calls[-1]
    assert u['max_tokens'] == 16
    assert u['extra_body'] == {'reasoning_effort': 'none'}


@pytest.mark.asyncio
async def test_explicit_greedy_sampling_overrides_endpoint_defaults(monkeypatch):
    fake = _FakeClient()
    ep = Endpoint('http://m/v1', '', 'qwen4-35b', reasoning_effort='high', temperature=1.0, top_p=0.95)
    model = ResearchModel(ep, sampling=GREEDY)
    monkeypatch.setattr(ResearchModel, 'client', property(lambda self: fake))

    await model([{'role': 'user', 'content': 'hi'}], 512, 30, purpose='agent')
    assert fake.calls[0]['temperature'] == 0
    assert 'top_p' not in fake.calls[0]
