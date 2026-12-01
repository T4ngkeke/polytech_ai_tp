"""
model_routing.py — resolve the dynamic ``system_configs`` key/value map into
a structured model-routing config.

The single LLM is split into a routing table: the default model, embedding,
rerank, the research agent and vision each have
their own optional endpoint/key/model. The rule is **opt-in fallback**: an empty
endpoint/model falls back to the main LLM, so a single-engine setup works
as is, while an admin can point a role at another model. An empty key is the
shared key (LLM_API_KEY), except for a role that calls the main server, which
sends the main model's key (MAIN_API_KEY, itself empty = the shared key).

Pure function over a plain mapping — no DB, no HTTP — so it is trivially testable.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from backend.app.config import settings

# Defaults that mirror seed.py, used only when a key is entirely absent.
_DEFAULT_EMBEDDING_MODEL = "BAAI/bge-m3"
_DEFAULT_RERANK_MODEL = "Qwen/Qwen3-Reranker-0.6B"
_DEFAULT_TOKEN_ALPHA = 0.2
_DEFAULT_TOKEN_BETA = 1.0


@dataclass(frozen=True)
class Endpoint:
    """An OpenAI-compatible endpoint: where to call and which model to ask for."""

    base_url: str
    api_key: str
    model: str


@dataclass(frozen=True)
class ModelRouting:
    llm: Endpoint
    # The key a server sends when it has none of its own (LLM_API_KEY).
    shared_key: str
    embedding: Endpoint
    rerank: Endpoint
    # The agent's reasoning model, used by the research agent. Point it at
    # the big model: quality over latency.
    agent: Endpoint
    # Vision slot — images the research agent views and figure descriptions
    # teachers ask for. model == "" means the feature is OFF; it never falls back.
    vlm: Endpoint
    token_alpha: float
    token_beta: float


def _get(configs: Mapping[str, str], key: str, default: str = "") -> str:
    """Treat empty strings the same as missing — both trigger fallback."""
    value = configs.get(key)
    return value if value else default


def _to_float(raw: str, default: float) -> float:
    try:
        return float(raw)
    except (TypeError, ValueError):
        return default


def resolve_model_routing(configs: Mapping[str, str]) -> ModelRouting:
    """Resolve raw ``system_configs`` values into a :class:`ModelRouting`."""
    main_base = _get(configs, "LLM_BASE_URL", settings.LLM_BASE_URL)
    # LLM_API_KEY is the shared key: every server sends it unless it has its
    # own. MAIN_API_KEY is the main model's own key (empty = the shared key).
    shared_key = _get(configs, "LLM_API_KEY", settings.LLM_API_KEY)
    main_key = _get(configs, "MAIN_API_KEY", shared_key)
    main_model = _get(configs, "LLM_MODEL", settings.LLM_MODEL)

    llm = Endpoint(base_url=main_base, api_key=main_key, model=main_model)

    def slot(url_name: str, key_name: str) -> tuple[str, str]:
        """URL and key of a slot that can inherit the main model: with no URL
        of its own it calls the main server with the main key; with its own
        URL and no key it sends the shared key."""
        url = _get(configs, url_name, "")
        return (url or main_base, _get(configs, key_name, shared_key if url else main_key))

    emb_url, emb_key = slot("EMBEDDING_URL", "EMBEDDING_API_KEY")
    embedding = Endpoint(
        base_url=emb_url,
        api_key=emb_key,
        model=_get(configs, "EMBEDDING_MODEL", _DEFAULT_EMBEDDING_MODEL),
    )

    # Rerank URL has NO fallback: empty means "rerank disabled, degrade to
    # fusion-only ordering". Only the API key falls back to the shared key.
    # RERANK_ENABLED "off" (the admin switch) disables it and keeps the URL.
    rerank_on = _get(configs, "RERANK_ENABLED", "on") != "off"
    rerank = Endpoint(
        base_url=_get(configs, "RERANK_URL", "") if rerank_on else "",
        api_key=_get(configs, "RERANK_API_KEY", shared_key),
        model=_get(configs, "RERANK_MODEL", _DEFAULT_RERANK_MODEL),
    )

    agent_url, agent_key = slot("AGENT_BASE_URL", "AGENT_API_KEY")
    agent = Endpoint(
        base_url=agent_url,
        api_key=agent_key,
        model=_get(configs, "AGENT_MODEL", main_model),
    )

    # Vision slot for garbled-formula transcription. Opt-in: an empty
    # model means OFF and never falls back to the main chat model (sending
    # images to a text model would fail or hallucinate). URL/key do inherit,
    # for the common case where the main engine itself is multimodal.
    vlm_url, vlm_key = slot("VLM_BASE_URL", "VLM_API_KEY")
    vlm = Endpoint(
        base_url=vlm_url,
        api_key=vlm_key,
        model=_get(configs, "VLM_MODEL", ""),
    )

    return ModelRouting(
        llm=llm,
        shared_key=shared_key,
        embedding=embedding,
        rerank=rerank,
        agent=agent,
        vlm=vlm,
        token_alpha=_to_float(_get(configs, "TOKEN_ALPHA", ""), _DEFAULT_TOKEN_ALPHA),
        token_beta=_to_float(_get(configs, "TOKEN_BETA", ""), _DEFAULT_TOKEN_BETA),
    )
