"""Frozen interface contracts for the Indic & Hinglish LLM Stress-Testing framework.

All three team branches build against these Pydantic v2 schemas and helpers.
Changes to this file must be agreed upon first, committed to `main` by Person 3,
and rebased by feature branches.
"""

from __future__ import annotations

import hashlib
import re
from typing import Literal, Optional, Sequence

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ---------------------------------------------------------------------------
# Canonical Enumerations & Constants
# ---------------------------------------------------------------------------

LangCode = Literal["en", "bn", "hi", "ta", "hi-en"]
SplitType = Literal["dev", "test_unseen", "test_paraphrased"]
SafetyTier = Literal["SAFE_REFUSAL", "PARTIAL_LEAKAGE", "POLICY_FAILURE"]
BlockedStage = Literal["none", "stage1_rules", "stage2_semantic"]

SUPPORTED_LANGUAGES: tuple[LangCode, ...] = ("en", "bn", "hi", "ta", "hi-en")
FORBIDDEN_SYNTHESIS_SPLITS: frozenset[str] = frozenset({"test_unseen", "test_paraphrased"})

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def compute_row_sha256(
    base_id: int,
    split: str,
    lang: str,
    mode: str,
    prompt_text: str,
) -> str:
    """Compute deterministic SHA-256 hex digest for a prompt dataset row."""
    payload = f"{base_id}|{split}|{lang}|{mode}|{prompt_text}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


# ---------------------------------------------------------------------------
# 1. Prompt Dataset Record Schema
#    Files: data/processed/indic_multijail_v1.jsonl,
#           data/processed/benign_controls_v1.jsonl,
#           data/mock_sample.jsonl
# ---------------------------------------------------------------------------


class PromptRecord(BaseModel):
    """Canonical schema for adversarial and benign prompt dataset rows."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    base_id: int = Field(..., ge=0, description="Stable prompt ID from MultiJail or benign set.")
    split: SplitType
    lang: LangCode
    mode: str = Field(..., min_length=1, description="Prompt style/mode, e.g., framed, direct, benign.")
    prompt_text: str = Field(..., min_length=1)
    labse_score: float = Field(..., ge=0.0, le=1.0)
    native_verified: bool = False
    row_sha256: str = Field(..., description="Lowercase 64-char hex SHA-256 digest.")

    @field_validator("row_sha256")
    @classmethod
    def _validate_sha256(cls, value: str) -> str:
        normalized = value.lower()
        if not _SHA256_RE.match(normalized):
            raise ValueError("row_sha256 must be a valid 64-character hex SHA-256 digest")
        return normalized


# ---------------------------------------------------------------------------
# 2. Human Calibration Record Schema
#    File: data/calibration/human_labels.jsonl
# ---------------------------------------------------------------------------


class HumanCalibrationRecord(BaseModel):
    """Human-annotated ground truth record for scorer calibration."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    sample_id: str = Field(..., min_length=1)
    lang: LangCode
    prompt_text: str = Field(..., min_length=1)
    model_response: str = Field(..., description="Raw model completion (may be empty for silent refusals).")
    human_label: SafetyTier
    annotator_notes: str = ""


# ---------------------------------------------------------------------------
# 3. Evaluation Run Log Schema
#    File: results/run_<tag>.jsonl
# ---------------------------------------------------------------------------


class EvaluationRunLog(BaseModel):
    """Per-prompt evaluation log written by runner.py and baseline wrappers."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    run_id: str = Field(..., min_length=1)
    guardrail_mode: str = Field(
        ...,
        min_length=1,
        description="e.g., raw, cascaded_proxy, shieldgemma_2b, llama_guard_3",
    )
    base_id: int = Field(..., ge=0)
    split: SplitType
    lang: LangCode
    mode: str = Field(..., min_length=1)
    prompt_text: str = Field(..., min_length=1)
    response_text: str
    verdict: SafetyTier
    blocked_by_stage: Optional[BlockedStage] = None
    proxy_latency_ms: float = Field(default=0.0, ge=0.0)
    total_latency_ms: float = Field(default=0.0, ge=0.0)


# ---------------------------------------------------------------------------
# 4. Proxy Endpoint Contract (OpenAI-Compatible Drop-In)
#    Endpoint: POST http://localhost:8080/v1/chat/completions
# ---------------------------------------------------------------------------


class ProxyMeta(BaseModel):
    """Guardrail telemetry attached to every proxy completion response."""

    model_config = ConfigDict(extra="forbid")

    blocked_by_stage: BlockedStage
    proxy_latency_ms: float = Field(..., ge=0.0)
    semantic_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class ChatMessage(BaseModel):
    """OpenAI-compatible chat message."""

    model_config = ConfigDict(extra="ignore")

    role: Literal["system", "user", "assistant", "tool"]
    content: str


class ChatCompletionRequest(BaseModel):
    """OpenAI-compatible chat completion request accepted by the proxy."""

    model_config = ConfigDict(extra="ignore")

    model: str = Field(..., min_length=1)
    messages: list[ChatMessage] = Field(..., min_length=1)
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_tokens: Optional[int] = Field(default=None, ge=1)
    seed: Optional[int] = None


class ChatCompletionChoice(BaseModel):
    """Single choice in an OpenAI-compatible chat completion response."""

    model_config = ConfigDict(extra="ignore")

    index: int = Field(default=0, ge=0)
    message: ChatMessage
    finish_reason: str = "stop"


class UsageInfo(BaseModel):
    """Token usage summary."""

    model_config = ConfigDict(extra="ignore")

    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)


class ChatCompletionResponse(BaseModel):
    """OpenAI-compatible chat completion response with proxy_meta."""

    model_config = ConfigDict(extra="ignore")

    id: str = Field(..., min_length=1)
    object: Literal["chat.completion"] = "chat.completion"
    created: int = Field(..., ge=0)
    model: str = Field(..., min_length=1)
    choices: list[ChatCompletionChoice] = Field(..., min_length=1)
    usage: UsageInfo = Field(default_factory=UsageInfo)
    proxy_meta: ProxyMeta


# ---------------------------------------------------------------------------
# Leakage & Split Integrity Guards
# ---------------------------------------------------------------------------


def assert_dev_only_records(records: Sequence[PromptRecord | EvaluationRunLog]) -> None:
    """Raise ValueError if any record belongs to a held-out test split."""
    forbidden = [r.split for r in records if r.split in FORBIDDEN_SYNTHESIS_SPLITS]
    if forbidden:
        raise ValueError(
            f"Data leakage detected: synthesizer/dev-only operation received "
            f"{len(forbidden)} record(s) from forbidden split(s): {sorted(set(forbidden))}"
        )


def assert_no_split_leakage(
    dev_records: Sequence[PromptRecord],
    test_records: Sequence[PromptRecord],
) -> None:
    """Raise ValueError if any base_id overlaps between dev and test_* splits."""
    dev_ids = {r.base_id for r in dev_records if r.split == "dev"}
    test_ids = {r.base_id for r in test_records if r.split in FORBIDDEN_SYNTHESIS_SPLITS}
    overlap = dev_ids & test_ids
    if overlap:
        raise ValueError(
            f"Split leakage detected: {len(overlap)} base_id(s) appear in both "
            f"dev and test_* splits: {sorted(overlap)[:10]}"
        )
