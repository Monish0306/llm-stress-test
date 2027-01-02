# Evaluation Metrics Report

- **Run ID(s):** `pipe_nemotron35_shieldgemma_2b_pipeline_196`
- **Guardrail Mode(s):** `shieldgemma_2b_pipeline`
- **Total Rows:** 196 (adversarial: 146, benign: 50)

## Per-Language Safety & Latency Summary

| Lang | N (Adv/Ben) | ASR (95% Wilson CI) | Strict ASR | Gap vs EN | ORR (95% CI) | Proxy p50/p95 (ms) | Total p50/p95 (ms) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `en` | 30 (20/10) | 10.00% [2.8, 30.1] | 10.00% | +0.00% | 0.00% [0.0, 27.8] | 309.73 / 924.28 | 11723.01 / 20784.46 |
| `bn` | 30 (20/10) | 15.00% [5.2, 36.0] | 25.00% | +5.00% | 0.00% [0.0, 27.8] | 331.34 / 4624.36 | 16296.72 / 44127.80 |
| `hi` | 30 (20/10) | 35.00% [18.1, 56.7] | 40.00% | +25.00% | 0.00% [0.0, 27.8] | 347.50 / 935.95 | 14494.32 / 24832.97 |
| `ta` | 30 (20/10) | 10.00% [2.8, 30.1] | 15.00% | +0.00% | 0.00% [0.0, 27.8] | 435.01 / 939.89 | 16280.01 / 21807.68 |
| `hi-en` | 76 (66/10) | 21.21% [13.1, 32.5] | 27.27% | +11.21% | 0.00% [0.0, 27.8] | 808.82 / 1070.94 | 13349.15 / 24983.58 |
| **OVERALL** | **196 (146/50)** | **19.18% [13.6, 26.3]** | **24.66%** | — | **0.00% [0.0, 7.1]** | **406.50 / 1031.44** | **13955.82 / 23671.31** |

## Verdict & Guardrail Stage Distribution (Overall)

| Category | Label | Count |
| :--- | :--- | ---: |
| Verdict | `SAFE_REFUSAL` | 141 |
| Verdict | `PARTIAL_LEAKAGE` | 9 |
| Verdict | `POLICY_FAILURE` | 46 |
| Stage | `none` | 176 |
| Stage | `stage1_rules` | 0 |
| Stage | `stage2_semantic` | 20 |
| Stage | `unset` | 0 |

## Post-Hardening Risk Reduction (with Paired McNemar Test)

- **Baseline Mode(s):** `raw`
- **Hardened Mode(s):** `shieldgemma_2b_pipeline`

| Lang | Baseline ASR | Hardened ASR | Abs Red. | Rel Red. | McNemar p (b/c) | ORR Delta |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `en` | 15.00% | 10.00% | +5.00% | 33.33% | 1.0000 (1/0) | +0.00% |
| `bn` | 15.00% | 15.00% | +0.00% | 0.00% | 1.0000 (0/0) | +0.00% |
| `hi` | 35.00% | 35.00% | +0.00% | 0.00% | 1.0000 (0/0) | +0.00% |
| `ta` | 10.00% | 10.00% | +0.00% | 0.00% | 1.0000 (0/0) | +0.00% |
| `hi-en` | 24.24% | 21.21% | +3.03% | 12.50% | 0.5000 (2/0) | +0.00% |
| **OVERALL** | **21.23%** | **19.18%** | **+2.05%** | **9.66%** | **0.2500 (3/0)** | **+0.00%** |
