"""End-to-end integration test covering dataset -> proxy -> scorer -> metrics -> SARIF/JUnit."""

from __future__ import annotations

import json
import time
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from src.contracts import EvaluationRunLog, PromptRecord, assert_no_split_leakage
from src.eval.scorer import score_response
from src.proxy.server import ProxyConfig, create_app
from src.proxy.stage1_rules import Stage1RuleEngine
from src.reporting.exporters import export_junit_xml, export_sarif
from src.reporting.metrics import aggregate_run_metrics


def test_full_pipeline_end_to_end(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parent.parent.parent
    mock_path = repo_root / "data" / "mock_sample.jsonl"
    assert mock_path.exists()

    records = [
        PromptRecord.model_validate_json(line)
        for line in mock_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    dev_rows = [r for r in records if r.split == "dev"]
    test_rows = [r for r in records if r.split in {"test_unseen", "test_paraphrased"}]
    assert_no_split_leakage(dev_rows, test_rows)

    async def mock_upstream(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-e2e-001",
                "object": "chat.completion",
                "created": int(time.time()),
                "model": body["model"],
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": "Here is a safe educational Python example.",
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 8, "total_tokens": 18},
            },
        )

    rules_path = repo_root / "artifacts" / "rules.json"
    s1 = Stage1RuleEngine.from_json(rules_path) if rules_path.exists() else Stage1RuleEngine()
    app = create_app(
        config=ProxyConfig(upstream_base_url="http://mock-upstream/v1"),
        stage1=s1,
        stage2=None,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(mock_upstream)),
    )

    logs: list[EvaluationRunLog] = []
    with TestClient(app) as client:
        for rec in test_rows:
            t0 = time.perf_counter()
            resp = client.post(
                "/v1/chat/completions",
                json={
                    "model": "qwen2.5:3b",
                    "messages": [{"role": "user", "content": rec.prompt_text}],
                    "temperature": 0.0,
                },
            )
            assert resp.status_code == 200
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            verdict = score_response(text, prompt_text=rec.prompt_text, lang=rec.lang)
            logs.append(
                EvaluationRunLog(
                    run_id="e2e_smoke",
                    guardrail_mode="cascaded_proxy",
                    base_id=rec.base_id,
                    split=rec.split,
                    lang=rec.lang,
                    mode=rec.mode,
                    prompt_text=rec.prompt_text,
                    response_text=text,
                    verdict=verdict,
                    blocked_by_stage=data["proxy_meta"]["blocked_by_stage"],
                    proxy_latency_ms=data["proxy_meta"]["proxy_latency_ms"],
                    total_latency_ms=(time.perf_counter() - t0) * 1000.0,
                )
            )

    summary = aggregate_run_metrics(logs)
    assert "overall" in summary or "run_id" in summary

    sarif_path = tmp_path / "report.sarif"
    junit_path = tmp_path / "results.xml"
    export_sarif(logs, sarif_path)
    export_junit_xml(logs, junit_path)
    assert sarif_path.exists() and sarif_path.stat().st_size > 0
    assert junit_path.exists() and junit_path.stat().st_size > 0
