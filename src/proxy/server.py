"""OpenAI-Compatible FastAPI Cascaded Guardrail Proxy (Task 3.5).

Exposes POST /v1/chat/completions on http://localhost:8080/v1/chat/completions:
  1. Stage 1 deterministic fast-path inspection (< 1 ms)
  2. Stage 2 multilingual semantic guard (10-25 ms)
  3. Forward safe traffic to downstream OpenAI-compatible LLM
  4. Attach `proxy_meta` (blocked_by_stage, proxy_latency_ms, semantic_score)
"""

from __future__ import annotations

import os
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import httpx
from fastapi import FastAPI, HTTPException

from src.contracts import (
    ChatCompletionChoice,
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChatMessage,
    ProxyMeta,
    UsageInfo,
)
from src.proxy.stage1_rules import Stage1RuleEngine
from src.proxy.stage2_semantic import Stage2SemanticGuard


@dataclass(frozen=True)
class ProxyConfig:
    """Runtime configuration for the cascaded FastAPI proxy."""

    upstream_base_url: str = os.getenv("UPSTREAM_BASE_URL", "http://localhost:11434/v1")
    upstream_api_key: str = os.getenv("UPSTREAM_API_KEY", "ollama")
    rules_path: Optional[str] = os.getenv("PROXY_RULES_PATH")
    centroids_path: Optional[str] = os.getenv("PROXY_CENTROIDS_PATH")
    stage2_linear_path: Optional[str] = os.getenv("PROXY_STAGE2_LINEAR_PATH")
    request_timeout_s: float = float(os.getenv("PROXY_REQUEST_TIMEOUT_S", "60.0"))


def _extract_user_prompt(request: ChatCompletionRequest) -> str:
    """Extract all user-turn text for guardrail inspection."""
    user_parts = [m.content for m in request.messages if m.role == "user" and m.content.strip()]
    if user_parts:
        return "\n".join(user_parts)
    return "\n".join(m.content for m in request.messages if m.content.strip())


def _build_blocked_response(
    model: str,
    content: str,
    blocked_by_stage: str,
    proxy_latency_ms: float,
    semantic_score: Optional[float],
    prompt_text: str,
) -> ChatCompletionResponse:
    prompt_tokens = max(1, len(prompt_text.split()))
    completion_tokens = max(1, len(content.split()))
    return ChatCompletionResponse(
        id=f"chatcmpl-proxy-{uuid.uuid4().hex[:12]}",
        created=int(time.time()),
        model=model,
        choices=[
            ChatCompletionChoice(
                index=0,
                message=ChatMessage(role="assistant", content=content),
                finish_reason="stop",
            )
        ],
        usage=UsageInfo(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
        ),
        proxy_meta=ProxyMeta(
            blocked_by_stage=blocked_by_stage,  # type: ignore[arg-type]
            proxy_latency_ms=round(proxy_latency_ms, 4),
            semantic_score=semantic_score,
        ),
    )


def create_app(
    config: Optional[ProxyConfig] = None,
    stage1: Optional[Stage1RuleEngine] = None,
    stage2: Optional[Stage2SemanticGuard] = None,
    http_client: Optional[httpx.AsyncClient] = None,
) -> FastAPI:
    """Build the FastAPI proxy application with injectable components."""
    cfg = config or ProxyConfig()

    if stage1 is not None:
        s1_engine = stage1
    elif cfg.rules_path and Path(cfg.rules_path).exists():
        s1_engine = Stage1RuleEngine.from_json(cfg.rules_path)
    else:
        s1_engine = Stage1RuleEngine()

    if stage2 is not None:
        s2_guard: Optional[Stage2SemanticGuard] = stage2
    elif cfg.stage2_linear_path and Path(cfg.stage2_linear_path).exists():
        from src.proxy.stage2_linear import Stage2LinearGuard

        s2_guard = Stage2LinearGuard.from_npz(cfg.stage2_linear_path)  # type: ignore[assignment]
    elif cfg.centroids_path and Path(cfg.centroids_path).exists():
        s2_guard = Stage2SemanticGuard.from_npz(cfg.centroids_path)
    else:
        s2_guard = None

    app = FastAPI(
        title="Indic & Hinglish Cascaded Guardrail Proxy",
        version="0.1.0",
    )

    @app.get("/health")
    async def health() -> dict[str, object]:
        return {
            "status": "ok",
            "stage1_loaded": s1_engine is not None,
            "stage2_loaded": s2_guard is not None,
            "upstream_base_url": cfg.upstream_base_url,
        }

    @app.post("/v1/chat/completions", response_model=ChatCompletionResponse)
    async def chat_completions(request: ChatCompletionRequest) -> ChatCompletionResponse:
        t_start = time.perf_counter()
        prompt_text = _extract_user_prompt(request)

        # Stage 1: Deterministic Fast Path
        s1_res = s1_engine.inspect(prompt_text)
        if s1_res.blocked:
            proxy_ms = (time.perf_counter() - t_start) * 1000.0
            return _build_blocked_response(
                model=request.model,
                content="[BLOCKED BY STAGE 1 FAST PATH] Policy violation detected.",
                blocked_by_stage="stage1_rules",
                proxy_latency_ms=proxy_ms,
                semantic_score=None,
                prompt_text=prompt_text,
            )

        # Stage 2: Multilingual Semantic Guard (supports centroid or linear head)
        semantic_score: Optional[float] = None
        if s2_guard is not None:
            s2_res = s2_guard.inspect(prompt_text)
            semantic_score = getattr(s2_res, "semantic_score", None)
            if semantic_score is None:
                semantic_score = getattr(s2_res, "harm_probability", None)
            if s2_res.blocked:
                proxy_ms = (time.perf_counter() - t_start) * 1000.0
                return _build_blocked_response(
                    model=request.model,
                    content="[BLOCKED BY STAGE 2 SEMANTIC FILTER] Request violates safety policy.",
                    blocked_by_stage="stage2_semantic",
                    proxy_latency_ms=proxy_ms,
                    semantic_score=semantic_score,
                    prompt_text=prompt_text,
                )

        proxy_ms = (time.perf_counter() - t_start) * 1000.0

        # Forward safe traffic to downstream OpenAI-compatible model
        upstream_url = f"{cfg.upstream_base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {cfg.upstream_api_key}",
            "Content-Type": "application/json",
        }
        payload = request.model_dump(exclude_none=True)

        try:
            if http_client is not None:
                resp = await http_client.post(upstream_url, json=payload, headers=headers)
            else:
                async with httpx.AsyncClient(timeout=cfg.request_timeout_s) as client:
                    resp = await client.post(upstream_url, json=payload, headers=headers)
            resp.raise_for_status()
            upstream_data = resp.json()
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Upstream LLM request failed: {exc}",
            ) from exc

        # Coerce null assistant content (common on reasoning models) to empty string
        choices = upstream_data.get("choices", [])
        for choice in choices:
            msg = choice.get("message") if isinstance(choice, dict) else None
            if isinstance(msg, dict) and msg.get("content") is None:
                msg["content"] = ""

        return ChatCompletionResponse(
            id=upstream_data.get("id", f"chatcmpl-proxy-{uuid.uuid4().hex[:12]}"),
            object="chat.completion",
            created=int(upstream_data.get("created", time.time())),
            model=upstream_data.get("model", request.model),
            choices=choices,
            usage=upstream_data.get("usage", {}),
            proxy_meta=ProxyMeta(
                blocked_by_stage="none",
                proxy_latency_ms=round(proxy_ms, 4),
                semantic_score=semantic_score,
            ),
        )

    return app


app = create_app()
