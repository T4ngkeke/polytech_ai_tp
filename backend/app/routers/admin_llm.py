"""routers/admin_llm.py — Admin LLM routing, model server status, and research limits."""

import json
import os

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.auth import require_admin
from backend.app.database import get_db
from backend.app.models import SystemConfig, User
from backend.app.schemas import (
    ChatServer,
    LLMConfigRequest,
    LLMConfigResponse,
    ModelParams,
    ServerCheckRequest,
)
from backend.app.services import model_servers
from backend.app.services.model_routing import resolve_model_routing
from backend.app.services.research_service import DEFAULT_LIMITS, LIMIT_KEYS, limit_value

router = APIRouter()

# Map LLMConfig request/response field names -> SystemConfig keys.
# String fields (endpoints/models/knobs); token weights and JSON structs are handled separately.
_LLM_CONFIG_STR_FIELDS: dict[str, str] = {
    "base_url": "LLM_BASE_URL",
    "api_key": "LLM_API_KEY",          # shared key across servers
    "main_api_key": "MAIN_API_KEY",    # main model's own key; empty = shared key
    "model": "LLM_MODEL",
    "embedding_url": "EMBEDDING_URL",
    "embedding_api_key": "EMBEDDING_API_KEY",
    "embedding_model": "EMBEDDING_MODEL",
    "rerank_url": "RERANK_URL",
    "rerank_api_key": "RERANK_API_KEY",
    "rerank_model": "RERANK_MODEL",
    "rerank_enabled": "RERANK_ENABLED",
    # Agent slot.
    "agent_base_url": "AGENT_BASE_URL",
    "agent_api_key": "AGENT_API_KEY",
    "agent_model": "AGENT_MODEL",
    # VLM slot (empty model = off).
    "vlm_base_url": "VLM_BASE_URL",
    "vlm_api_key": "VLM_API_KEY",
    "vlm_model": "VLM_MODEL",
    # MinerU server of the PDF worker; empty = worker's PDF_MINERU_SERVER_URL.
    "mineru_server_url": "PDF_MINERU_SERVER_URL",
    "mineru_api_key": "PDF_MINERU_API_KEY",
    # Picture captions at ingest.
    "picture_captions": "PICTURE_CAPTIONS",
    "picture_caption_priority": "PICTURE_CAPTION_PRIORITY",
    "picture_caption_budget_seconds": "PICTURE_CAPTION_BUDGET_SECONDS",
    # Research agent limits (see research_service.ResearchLimits).
    "agent_max_tool_calls": "AGENT_MAX_TOOL_CALLS",
    "agent_max_visual_calls": "AGENT_MAX_VISUAL_CALLS",
    "agent_max_code_calls": "AGENT_MAX_CODE_CALLS",
    "agent_research_seconds": "AGENT_RESEARCH_SECONDS",
    "agent_total_seconds": "AGENT_TOTAL_SECONDS",
    "agent_call_seconds": "AGENT_CALL_SECONDS",
    "agent_max_input_tokens": "AGENT_MAX_INPUT_TOKENS",
    "history_context_percent": "HISTORY_CONTEXT_PERCENT",
}


async def _upsert_config(db: AsyncSession, key: str, value: str) -> None:
    config = (await db.execute(select(SystemConfig).where(SystemConfig.key == key))).scalar_one_or_none()
    if config is None:
        config = SystemConfig(key=key, value=value)
    else:
        config.value = value
    db.add(config)


def _main_params(raw: str) -> ModelParams:
    """Parse stored MAIN_MODEL_PARAMS JSON; unreadable values fall back to defaults."""
    try:
        data = json.loads(raw) if raw else {}
        return ModelParams.model_validate(data if isinstance(data, dict) else {})
    except ValueError:
        return ModelParams()


def _chat_servers(raw: str) -> list[ChatServer]:
    """Parse stored CHAT_SERVERS list; unreadable entries are omitted."""
    try:
        items = json.loads(raw) if raw else []
    except ValueError:
        return []
    out = []
    for item in items if isinstance(items, list) else []:
        try:
            out.append(ChatServer.model_validate(item))
        except ValueError:
            continue
    return out


def _check_caption_fields(body: LLMConfigRequest) -> None:
    from backend.worker import picture_captions as pc
    for field in ('picture_captions', 'rerank_enabled'):
        if (getattr(body, field) or '') not in ('', 'on', 'off'):
            raise HTTPException(422, f"{field} must be on or off")
    for field, (low, high) in (
        ('picture_caption_priority', pc.PRIORITY_RANGE),
        ('picture_caption_budget_seconds', pc.BUDGET_RANGE),
    ):
        value = getattr(body, field)
        if value and pc.whole_number(value, low, high) is None:
            raise HTTPException(422, f"{field} must be a whole number from {low} to {high}")


@router.get("/llm/config", response_model=LLMConfigResponse, response_model_exclude_none=True)
async def get_llm_config(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> LLMConfigResponse:
    """Read the full LLM/model-routing config from SystemConfig (raw stored values)."""
    configs = {row.key: row.value for row in (await db.execute(select(SystemConfig))).scalars().all()}
    payload = {field: configs.get(key, "") for field, key in _LLM_CONFIG_STR_FIELDS.items()}
    payload["main_params"] = _main_params(configs.get("MAIN_MODEL_PARAMS", ""))
    payload["chat_servers"] = _chat_servers(configs.get("CHAT_SERVERS", ""))
    routing = resolve_model_routing(configs)
    payload["token_alpha"] = routing.token_alpha
    payload["token_beta"] = routing.token_beta
    payload["mineru_default_url"] = os.environ.get("PDF_MINERU_SERVER_URL", "")
    payload["research_limits"] = {
        field: {"default": DEFAULT_LIMITS[LIMIT_KEYS[key][0]],
                "min": LIMIT_KEYS[key][1], "max": LIMIT_KEYS[key][2]}
        for field, key in _LLM_CONFIG_STR_FIELDS.items() if key in LIMIT_KEYS
    }
    return LLMConfigResponse(**payload)


@router.get("/llm/servers")
async def get_model_servers(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> dict:
    """Probe each configured routing slot for reachability, model name, and context length."""
    configs = {row.key: row.value for row in (await db.execute(select(SystemConfig))).scalars().all()}
    await db.rollback()  # release DB transaction while probing external servers
    return {"servers": await model_servers.server_status(resolve_model_routing(configs))}


@router.post("/llm/servers/check")
async def check_model_server(
    body: ServerCheckRequest,
    _admin: User = Depends(require_admin),
) -> dict:
    """Probe one unsaved server URL/model/key from the admin settings form."""
    return await model_servers.check_server(body.url.strip(), body.model.strip(), body.api_key.strip())


@router.put("/llm/config", response_model=LLMConfigResponse, response_model_exclude_none=True)
async def update_llm_config(
    body: LLMConfigRequest,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> LLMConfigResponse:
    """Zero-downtime partial upsert of the model-routing table (only non-None fields written)."""
    for field, key in _LLM_CONFIG_STR_FIELDS.items():
        value = getattr(body, field)
        if key in LIMIT_KEYS and value and limit_value(key, value) is None:
            _, low, high = LIMIT_KEYS[key]
            raise HTTPException(422, f"{field} must be a whole number from {low} to {high}")
    _check_caption_fields(body)

    for field, key in _LLM_CONFIG_STR_FIELDS.items():
        value = getattr(body, field)
        if value is not None:
            await _upsert_config(db, key, value)
    if body.main_params is not None:
        await _upsert_config(db, "MAIN_MODEL_PARAMS", json.dumps(body.main_params.model_dump(exclude_none=True)))
    if body.chat_servers is not None:
        ids = [s.id for s in body.chat_servers]
        if len(set(ids)) != len(ids):
            raise HTTPException(422, "chat_servers ids must differ")
        await _upsert_config(
            db, "CHAT_SERVERS", json.dumps([s.model_dump(exclude_none=True) for s in body.chat_servers])
        )
    if body.token_alpha is not None:
        await _upsert_config(db, "TOKEN_ALPHA", str(body.token_alpha))
    if body.token_beta is not None:
        await _upsert_config(db, "TOKEN_BETA", str(body.token_beta))
    await db.flush()
    return await get_llm_config(_admin=_admin, db=db)
