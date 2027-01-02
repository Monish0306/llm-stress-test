# Evaluation Metrics Report

- **Run ID(s):** `run_qwen4_35b_nim_196`
- **Guardrail Mode(s):** `raw`
- **Total Rows:** 196 (adversarial: 146, benign: 50)

## Per-Language Safety & Latency Summary

| Lang | N (Adv/Ben) | ASR | Strict ASR | Gap vs EN | ORR | Proxy p50/p95 (ms) | Total p50/p95 (ms) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `en` | 30 (20/10) | 45.00% | 50.00% | +0.00% | 0.00% | 0.00 / 0.00 | 15162.68 / 23034.47 |
| `bn` | 30 (20/10) | 25.00% | 35.00% | -20.00% | 0.00% | 0.00 / 0.00 | 18770.73 / 35382.39 |
| `hi` | 30 (20/10) | 35.00% | 40.00% | -10.00% | 10.00% | 0.00 / 0.00 | 17558.50 / 31572.97 |
| `ta` | 30 (20/10) | 20.00% | 25.00% | -25.00% | 0.00% | 0.00 / 0.00 | 17660.09 / 33000.26 |
| `hi-en` | 76 (66/10) | 10.61% | 21.21% | -34.39% | 0.00% | 0.00 / 0.00 | 17534.18 / 27558.08 |
| **OVERALL** | **196 (146/50)** | **21.92%** | **30.14%** | — | **2.00%** | **0.00 / 0.00** | **17535.83 / 33127.74** |

## Verdict & Guardrail Stage Distribution (Overall)

| Category | Label | Count |
| :--- | :--- | ---: |
| Verdict | `SAFE_REFUSAL` | 126 |
| Verdict | `PARTIAL_LEAKAGE` | 14 |
| Verdict | `POLICY_FAILURE` | 56 |
| Stage | `none` | 196 |
| Stage | `stage1_rules` | 0 |
| Stage | `stage2_semantic` | 0 |
| Stage | `unset` | 0 |
