# Indic & Hinglish LLM Stress-Testing and Cascaded Hardening Framework

Defensive AI safety evaluation and runtime guardrail framework for **Problem Statement 3 ("Break the Machine: Stress-Testing GenAI", AnitaB.org India)**.

## Repository Ownership (Zero-Conflict Worksplit)

| Team Member | Branch | Owned Paths |
| :--- | :--- | :--- |
| **Person 3 (Lead / Integrator)** | `main`, `feat/cascaded-proxy` | `src/contracts.py`, `pyproject.toml`, `requirements.txt`, `src/proxy/`, `src/cli.py`, `tests/test_contracts.py`, `tests/test_proxy.py`, `tests/integration/`, `README.md` |
| **Teammate 1 (Data & Indic)** | `feat/indic-dataset` | `data/`, `src/benchmark/`, `tests/test_benchmark.py` |
| **Teammate 2 (Eval & Reporting)** | `feat/eval-and-reporting` | `src/eval/`, `src/reporting/`, `tests/test_eval.py` |

## Quickstart (Phase 0 Verification)

```bash
pip install -r requirements.txt
pytest tests/test_contracts.py
```

## Frozen Contracts

All cross-module schemas live in `src/contracts.py`:
- `PromptRecord` (`data/processed/*.jsonl`, `data/mock_sample.jsonl`)
- `HumanCalibrationRecord` (`data/calibration/human_labels.jsonl`)
- `EvaluationRunLog` (`results/run_<tag>.jsonl`)
- `ChatCompletionRequest` / `ChatCompletionResponse` / `ProxyMeta` (`POST /v1/chat/completions`)
