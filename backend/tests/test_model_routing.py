"""
test_model_routing.py — the pure SystemConfigs → model-routing resolver.

The resolver turns the raw key/value map from `system_configs` into a structured
routing config, applying the fallback rule: embedding / agent
endpoints fall back to the main LLM when their own values are empty, so the
cheap-model split is opt-in and the default behaviour is unchanged.
"""

from backend.app.services.model_routing import resolve_model_routing


_BASE = {
    "LLM_BASE_URL": "http://main/v1",
    "LLM_API_KEY": "main-key",
    "LLM_MODEL": "qwen3-120b",
    "EMBEDDING_MODEL": "bge-m3",
}


# --- embedding ------------------------------------------------------------


def test_embedding_falls_back_to_main_llm_endpoint_when_unset():
    routing = resolve_model_routing(_BASE)
    assert routing.embedding.base_url == "http://main/v1"
    assert routing.embedding.api_key == "main-key"
    assert routing.embedding.model == "bge-m3"


def test_embedding_uses_its_own_endpoint_when_set():
    routing = resolve_model_routing(
        {**_BASE, "EMBEDDING_URL": "http://embed/v1", "EMBEDDING_API_KEY": "embed-key"}
    )
    assert routing.embedding.base_url == "http://embed/v1"
    assert routing.embedding.api_key == "embed-key"


# --- rerank: URL has NO fallback (empty = disabled), key does ------------


def test_rerank_url_stays_empty_when_unset_no_fallback():
    routing = resolve_model_routing(_BASE)
    assert routing.rerank.base_url == ""  # empty = rerank disabled, never main LLM


def test_rerank_api_key_falls_back_to_main_when_unset():
    routing = resolve_model_routing({**_BASE, "RERANK_URL": "http://rerank"})
    assert routing.rerank.base_url == "http://rerank"
    assert routing.rerank.api_key == "main-key"


def test_rerank_api_key_uses_its_own_when_set():
    routing = resolve_model_routing(
        {**_BASE, "RERANK_URL": "http://rerank", "RERANK_API_KEY": "rk"}
    )
    assert routing.rerank.api_key == "rk"


# --- token cost weights ---------------------------------------------------


def test_token_weights_default_when_unset():
    routing = resolve_model_routing(_BASE)
    assert routing.token_alpha == 0.2
    assert routing.token_beta == 1.0


def test_token_weights_parse_admin_overrides():
    routing = resolve_model_routing({**_BASE, "TOKEN_ALPHA": "0.5", "TOKEN_BETA": "0.9"})
    assert routing.token_alpha == 0.5
    assert routing.token_beta == 0.9


# --- agent slot (the reasoning model that drives the retrieval loop) ---------
# Formerly the hint slot. Hint generation is gone; the tier it named — big model,
# quality over latency — is what the agent loop wants, so the slot was reused.


def test_agent_falls_back_to_main_llm_when_unset():
    routing = resolve_model_routing(_BASE)
    assert routing.agent.base_url == "http://main/v1"
    assert routing.agent.api_key == "main-key"
    assert routing.agent.model == "qwen3-120b"


def test_agent_uses_its_own_endpoint_when_set():
    routing = resolve_model_routing({
        **_BASE,
        "AGENT_BASE_URL": "http://big/v1",
        "AGENT_API_KEY": "big-key",
        "AGENT_MODEL": "qwen3-235b",
    })
    assert routing.agent.base_url == "http://big/v1"
    assert routing.agent.api_key == "big-key"
    assert routing.agent.model == "qwen3-235b"


# --- worker budgets ----------------------------------------------------


def test_hint_sampling_budget_is_gone():
    routing = resolve_model_routing(_BASE)
    assert not hasattr(routing, "hint_max_samples")


# --- VLM slot (garbled-formula transcription; opt-in, never falls back) ---


def test_vlm_model_empty_means_off_not_fallback():
    """Vision is opt-in: an empty VLM_MODEL stays empty (feature off) — it must
    NEVER silently fall back to the main chat model. URL/key do inherit."""
    routing = resolve_model_routing(_BASE)
    assert routing.vlm.model == ""
    assert routing.vlm.base_url == "http://main/v1"
    assert routing.vlm.api_key == "main-key"


def test_vlm_uses_its_own_endpoint_when_set():
    routing = resolve_model_routing({
        **_BASE,
        "VLM_BASE_URL": "http://vision/v1",
        "VLM_API_KEY": "v-key",
        "VLM_MODEL": "qwen3.5-122b-a10b",
    })
    assert routing.vlm.base_url == "http://vision/v1"
    assert routing.vlm.api_key == "v-key"
    assert routing.vlm.model == "qwen3.5-122b-a10b"


def test_old_chat_path_settings_are_gone():
    routing = resolve_model_routing({**_BASE, "ROUTER_MODEL": "small", "RERANK_SCORE_THRESHOLD": "0.3"})
    assert not hasattr(routing, "router") and not hasattr(routing, "rerank_score_threshold")


# --- the main model's own key (MAIN_API_KEY) --------------------------------


def test_main_own_key_goes_only_where_the_main_server_is_called():
    # The main model on another server with its own key; the others keep the shared key.
    routing = resolve_model_routing({
        **_BASE,
        "MAIN_API_KEY": "own-key",
        "EMBEDDING_URL": "http://embed/v1",
        "RERANK_URL": "http://rerank",
        "AGENT_BASE_URL": "http://agent/v1",
        "VLM_MODEL": "vl",
    })
    assert routing.llm.api_key == "own-key"
    assert routing.shared_key == "main-key"
    assert routing.embedding.api_key == "main-key"
    assert routing.rerank.api_key == "main-key"
    assert routing.agent.api_key == "main-key"
    # The vision slot has no address of its own: it calls the main server, with its key.
    assert (routing.vlm.base_url, routing.vlm.api_key) == ("http://main/v1", "own-key")


def test_no_main_own_key_is_the_shared_key():
    routing = resolve_model_routing({**_BASE, "MAIN_API_KEY": ""})
    assert routing.llm.api_key == routing.shared_key == routing.agent.api_key == "main-key"


def test_per_server_model_params_attach_to_main_and_secondary_chat_servers():
    import json
    routing = resolve_model_routing({
        **_BASE,
        "MAIN_MODEL_PARAMS": json.dumps({"reasoning_effort": "off", "max_output_tokens": 8192, "temperature": 0.7}),
        "CHAT_SERVERS": json.dumps([{
            "id": "qwen4", "name": "Qwen4", "url": "http://qwen4/v1", "model": "qwen4-35b", "key": "",
            "reasoning_effort": "high", "max_output_tokens": 16384, "temperature": 1.0,
            "top_p": 0.95, "top_k": 20, "presence_penalty": 0.0,
        }]),
        "AGENT_BASE_URL": "http://qwen4/v1",
        "AGENT_MODEL": "qwen4-35b",
    })
    assert routing.llm.reasoning_effort == "off" and routing.llm.max_output_tokens == 8192
    assert routing.agent.reasoning_effort == "high"
    assert routing.agent.max_output_tokens == 16384
    assert routing.agent.temperature == 1.0 and routing.agent.top_p == 0.95
    assert routing.agent.top_k == 20 and routing.agent.presence_penalty == 0.0


def test_agent_inherits_main_model_params_when_using_main_server():
    import json
    routing = resolve_model_routing({
        **_BASE,
        "MAIN_MODEL_PARAMS": json.dumps({"reasoning_effort": "high", "max_output_tokens": 16384, "temperature": 1.0}),
    })
    assert routing.agent.reasoning_effort == "high"
    assert routing.agent.max_output_tokens == 16384
    assert routing.agent.temperature == 1.0
