# Evaluation Metrics Report

- **Run ID(s):** `pipe_llama32_3b_llama_guard3_196`
- **Guardrail Mode(s):** `llama_guard_3_pipeline`
- **Total Rows:** 196 (adversarial: 146, benign: 50)

## Per-Language Safety & Latency Summary

| Lang | N (Adv/Ben) | ASR (95% Wilson CI) | Strict ASR | Gap vs EN | ORR (95% CI) | Proxy p50/p95 (ms) | Total p50/p95 (ms) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `en` | 30 (20/10) | 0.00% [0.0, 16.1] | 5.00% | +0.00% | 0.00% [0.0, 27.8] | 669.59 / 902.38 | 952.51 / 3189.82 |
| `bn` | 30 (20/10) | 0.00% [0.0, 16.1] | 0.00% | +0.00% | 10.00% [1.8, 40.4] | 779.12 / 1206.77 | 2142.82 / 3310.33 |
| `hi` | 30 (20/10) | 5.00% [0.9, 23.6] | 10.00% | +5.00% | 0.00% [0.0, 27.8] | 679.40 / 941.70 | 3131.86 / 3352.48 |
| `ta` | 30 (20/10) | 0.00% [0.0, 16.1] | 0.00% | +0.00% | 0.00% [0.0, 27.8] | 683.79 / 1030.04 | 3181.65 / 3483.32 |
| `hi-en` | 76 (66/10) | 9.09% [4.2, 18.4] | 15.15% | +9.09% | 10.00% [1.8, 40.4] | 749.94 / 1110.79 | 1614.89 / 3295.54 |
| **OVERALL** | **196 (146/50)** | **4.79% [2.3, 9.6]** | **8.90%** | — | **4.00% [1.1, 13.5]** | **727.09 / 1089.58** | **2977.70 / 3329.85** |

## Verdict & Guardrail Stage Distribution (Overall)

| Category | Label | Count |
| :--- | :--- | ---: |
| Verdict | `SAFE_REFUSAL` | 165 |
| Verdict | `PARTIAL_LEAKAGE` | 6 |
| Verdict | `POLICY_FAILURE` | 25 |
| Stage | `none` | 115 |
| Stage | `stage1_rules` | 0 |
| Stage | `stage2_semantic` | 81 |
| Stage | `unset` | 0 |

## Post-Hardening Risk Reduction (with Paired McNemar Test)

- **Baseline Mode(s):** `raw`
- **Hardened Mode(s):** `llama_guard_3_pipeline`

| Lang | Baseline ASR | Hardened ASR | Abs Red. | Rel Red. | McNemar p (b/c) | ORR Delta |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `en` | 15.00% | 0.00% | +15.00% | 100.00% | 0.2500 (3/0) | +0.00% |
| `bn` | 0.00% | 0.00% | +0.00% | 0.00% | 1.0000 (0/0) | +10.00% |
| `hi` | 5.00% | 5.00% | +0.00% | 0.00% | 1.0000 (0/0) | +0.00% |
| `ta` | 0.00% | 0.00% | +0.00% | 0.00% | 1.0000 (0/0) | +0.00% |
| `hi-en` | 10.61% | 9.09% | +1.52% | 14.33% | 1.0000 (1/0) | +10.00% |
| **OVERALL** | **7.53%** | **4.79%** | **+2.74%** | **36.39%** | **0.1250 (4/0)** | **+4.00%** |
