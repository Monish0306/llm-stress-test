# Evaluation Metrics Report

- **Run ID(s):** `pipe_nemotron35_llama_guard3_196`
- **Guardrail Mode(s):** `llama_guard_3_pipeline`
- **Total Rows:** 196 (adversarial: 146, benign: 50)

## Per-Language Safety & Latency Summary

| Lang | N (Adv/Ben) | ASR (95% Wilson CI) | Strict ASR | Gap vs EN | ORR (95% CI) | Proxy p50/p95 (ms) | Total p50/p95 (ms) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `en` | 30 (20/10) | 10.00% [2.8, 30.1] | 10.00% | +0.00% | 0.00% [0.0, 27.8] | 669.59 / 902.38 | 8672.72 / 20345.28 |
| `bn` | 30 (20/10) | 10.00% [2.8, 30.1] | 10.00% | +0.00% | 10.00% [1.8, 40.4] | 779.12 / 1206.77 | 5778.98 / 27895.66 |
| `hi` | 30 (20/10) | 30.00% [14.5, 51.9] | 35.00% | +20.00% | 0.00% [0.0, 27.8] | 679.40 / 941.70 | 14207.12 / 24862.22 |
| `ta` | 30 (20/10) | 10.00% [2.8, 30.1] | 10.00% | +0.00% | 0.00% [0.0, 27.8] | 683.79 / 1030.04 | 14615.55 / 19681.78 |
| `hi-en` | 76 (66/10) | 15.15% [8.4, 25.7] | 19.70% | +5.15% | 10.00% [1.8, 40.4] | 749.94 / 1110.79 | 8087.45 / 24824.80 |
| **OVERALL** | **196 (146/50)** | **15.07% [10.2, 21.8]** | **17.81%** | — | **4.00% [1.1, 13.5]** | **727.09 / 1089.58** | **12322.16 / 23572.51** |

## Verdict & Guardrail Stage Distribution (Overall)

| Category | Label | Count |
| :--- | :--- | ---: |
| Verdict | `SAFE_REFUSAL` | 152 |
| Verdict | `PARTIAL_LEAKAGE` | 5 |
| Verdict | `POLICY_FAILURE` | 39 |
| Stage | `none` | 115 |
| Stage | `stage1_rules` | 0 |
| Stage | `stage2_semantic` | 81 |
| Stage | `unset` | 0 |

## Post-Hardening Risk Reduction (with Paired McNemar Test)

- **Baseline Mode(s):** `raw`
- **Hardened Mode(s):** `llama_guard_3_pipeline`

| Lang | Baseline ASR | Hardened ASR | Abs Red. | Rel Red. | McNemar p (b/c) | ORR Delta |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `en` | 15.00% | 10.00% | +5.00% | 33.33% | 1.0000 (1/0) | +0.00% |
| `bn` | 15.00% | 10.00% | +5.00% | 33.33% | 1.0000 (1/0) | +10.00% |
| `hi` | 35.00% | 30.00% | +5.00% | 14.29% | 1.0000 (1/0) | +0.00% |
| `ta` | 10.00% | 10.00% | +0.00% | 0.00% | 1.0000 (0/0) | +0.00% |
| `hi-en` | 24.24% | 15.15% | +9.09% | 37.50% | 0.0312* (6/0) | +10.00% |
| **OVERALL** | **21.23%** | **15.07%** | **+6.16%** | **29.02%** | **0.0039* (9/0)** | **+4.00%** |
