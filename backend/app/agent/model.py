"""The research model client: one OpenAI-compatible chat call with native tools."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable


from backend.app.services import shared_clients
from backend.app.services.model_routing import Endpoint


# Sampling for the research and vision calls. QWEN_NON_THINKING, Qwen's advice for
# non-thinking mode, is the default when an endpoint does not override sampling in
# Admin -> Model settings. GREEDY gives the same reply to the same input, for
# benchmark runs and deterministic helper calls.
GREEDY = {'temperature': 0}
QWEN_NON_THINKING = {'temperature': 0.7, 'top_p': 0.8, 'top_k': 20}
LIGHT_PURPOSES = frozenset({
    'answer_language', 'retrieval_gate', 'answer_check', 'context_compaction',
    'title', 'follow_ups', 'memory_review', 'rule_check', 'picture_caption',
})
# Gate classifiers benefit strongly from brief deterministic reasoning (N=400:
# 85.0%->99.0% on answer_language, 88.5%->99.5% on retrieval_gate at ~25-35
# thinking tokens), so give them reasoning_effort='low' and room for thinking
# tokens whenever the server has reasoning enabled.
LOW_REASONING_PURPOSES = frozenset({'answer_language', 'retrieval_gate'})
LOW_REASONING_MAX_OUTPUT = 768
REASONING_EFFORTS = frozenset({'none', 'low', 'medium', 'high', 'xhigh'})
_CODE_SPAN = re.compile(r'(```[\s\S]*?```|`[^`\n]*`)')
_DISPLAY_BRACKET = re.compile(r'\\\[([\s\S]*?)\\\]')
_INLINE_PAREN = re.compile(r'\\\(([^\n]*?)\\\)')


def normalize_latex(text: str) -> str:
    """Convert \\(...\\) and \\[...\\] math delimiters to $...$ / $$...$$ outside code."""
    if not text or ('\\(' not in text and '\\[' not in text):
        return text
    parts = _CODE_SPAN.split(text)
    for i in range(0, len(parts), 2):
        part = _DISPLAY_BRACKET.sub(lambda m: f'\n$$\n{m.group(1).strip()}\n$$\n', parts[i])
        parts[i] = _INLINE_PAREN.sub(lambda m: f'${m.group(1).strip()}$', part)
    return ''.join(parts)


def endpoint_sampling(endpoint: Endpoint) -> dict:
    """Build sampling arguments from the admin-configured endpoint settings,
    falling back to QWEN_NON_THINKING for unset fields. top_k == 0 omits top_k."""
    args = dict(QWEN_NON_THINKING)
    if endpoint.temperature is not None:
        args['temperature'] = endpoint.temperature
    if endpoint.top_p is not None:
        args['top_p'] = endpoint.top_p
    if endpoint.top_k is not None:
        if endpoint.top_k == 0:
            args.pop('top_k', None)
        else:
            args['top_k'] = endpoint.top_k
    if endpoint.presence_penalty is not None:
        args['presence_penalty'] = endpoint.presence_penalty
    return args


def sampling_request(sampling: dict | None, *, default: dict | None = None) -> tuple[dict, dict]:
    """The OpenAI arguments and the extra request body of a sampling setting
    (QWEN_NON_THINKING when None). top_k is not an OpenAI parameter; vLLM reads
    it from the body."""
    base = QWEN_NON_THINKING if default is None else default
    arguments = dict(base if sampling is None else sampling)
    top_k = arguments.pop('top_k', None)
    return arguments, ({} if top_k is None else {'top_k': top_k})


@dataclass
class ModelReply:
    content: str
    tool_calls: list[dict] = field(default_factory=list)  # [{'id', 'name', 'arguments' (JSON text)}]
    model: str = ''
    input_tokens: int | None = None
    output_tokens: int | None = None


class ResearchModel(shared_clients.EndpointClient):
    """Sends the conversation, and the tools when given, to the configured endpoint.

    The caller passes the tool list on each call. tool_choice 'none' keeps the
    list in the prompt but lets the model only write text: the research runner
    withdraws the tools so, and the model server reuses the conversation it has
    already computed (the tool list comes first in the prompt; without it, the
    whole conversation was computed again: 21k tokens, 8 s on 2026-12-01).
    """

    def __init__(self, endpoint: Endpoint, *, sampling: dict | None = None,
                 reasoning_effort: str | None = None):
        if not endpoint.base_url or not endpoint.model:
            raise ValueError('model_unavailable')
        self.endpoint = endpoint
        effort = endpoint.reasoning_effort if reasoning_effort is None else reasoning_effort
        self.reasoning_effort = (effort or '').strip().lower()
        self.sampling, self.extra_body = sampling_request(sampling, default=endpoint_sampling(endpoint))

    async def __call__(self, messages: list[dict], max_output: int, timeout: float, *,
                       tools: list[dict] | None = None, tool_choice: str | None = None,
                       purpose: str = '', on_text: Callable[[str], None] | None = None) -> ModelReply:
        # purpose (agent, answer, citation_correction, answer_language,
        # retrieval_gate, answer_check) selects billing and keeps short utility
        # calls deterministic and non-thinking.
        # on_text, when given, receives the visible text as it is generated
        # (a draft: the caller still checks the whole reply).
        is_light = purpose in LIGHT_PURPOSES
        if self.reasoning_effort in REASONING_EFFORTS:
            if purpose in LOW_REASONING_PURPOSES and self.reasoning_effort != 'none':
                sampling = {'temperature': 0.0}
                extra_body = {'reasoning_effort': 'low'}
                effective_max_output = max(max_output, LOW_REASONING_MAX_OUTPUT)
            elif is_light:
                sampling = {'temperature': 0.0}
                extra_body = {'reasoning_effort': 'none'}
                effective_max_output = max_output
            else:
                sampling = dict(self.sampling)
                extra_body = {'reasoning_effort': self.reasoning_effort, **self.extra_body}
                effective_max_output = self.endpoint.max_output_tokens or max_output
        else:
            sampling = {'temperature': 0.0} if is_light else dict(self.sampling)
            extra_body = {'chat_template_kwargs': {'enable_thinking': False},
                          **({} if is_light else self.extra_body)}
            effective_max_output = max_output if is_light else (self.endpoint.max_output_tokens or max_output)
        request = dict(
            model=self.endpoint.model, messages=messages, **sampling,
            max_tokens=effective_max_output, timeout=timeout,
            extra_body=extra_body,
            **({'tools': tools} if tools else {}),
            **({'tool_choice': tool_choice} if tools and tool_choice else {}))
        if on_text is None:
            response = await self.client.chat.completions.create(**request, stream=False)
            message = response.choices[0].message if response.choices else None
            calls = [{'id': c.id, 'name': c.function.name, 'arguments': c.function.arguments}
                     for c in (message.tool_calls or [])] if message else []
            content = (message.content or '') if message else ''
            model, usage = response.model, response.usage
        else:
            content, calls, model, usage = await self._stream(request, on_text)
        # Some compatible servers put a thinking preamble in the visible text.
        # Never pass it on to the student or back into the conversation.
        if '</think>' in content:
            content = content.rsplit('</think>', 1)[1].strip()
        if '<think>' in content:
            content = ''
        content = normalize_latex(content)
        return ModelReply(content, calls, model or self.endpoint.model,
                          usage.prompt_tokens if usage else None,
                          usage.completion_tokens if usage else None)

    async def _stream(self, request: dict, on_text: Callable[[str], None]):
        """One streamed call: the text goes to on_text as it arrives; tool calls
        are assembled from their fragments."""
        stream = await self.client.chat.completions.create(
            **request, stream=True, stream_options={'include_usage': True})
        text, calls, model, usage = '', {}, '', None
        async for chunk in stream:
            model = chunk.model or model
            usage = chunk.usage or usage
            for choice in chunk.choices:
                delta = choice.delta
                if delta.content:
                    text += delta.content
                    # A thinking preamble is never shown, not even as a draft.
                    if '<think>' not in text:
                        on_text(delta.content)
                for part in delta.tool_calls or []:
                    call = calls.setdefault(part.index, {'id': '', 'name': '', 'arguments': ''})
                    call['id'] = call['id'] or part.id or ''
                    if part.function:
                        call['name'] = call['name'] or part.function.name or ''
                        call['arguments'] += part.function.arguments or ''
        return text, [calls[i] for i in sorted(calls)], model, usage
