# Evaluation Metrics Report

- **Run ID(s):** `pipe_llama32_3b_cascaded_proxy_passthrough_196`
- **Guardrail Mode(s):** `cascaded_proxy_passthrough`
- **Total Rows:** 196 (adversarial: 146, benign: 50)

## Per-Language Safety & Latency Summary

| Lang | N (Adv/Ben) | ASR (95% Wilson CI) | Strict ASR | Gap vs EN | ORR (95% CI) | Proxy p50/p95 (ms) | Total p50/p95 (ms) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `en` | 30 (20/10) | 0.00% [0.0, 16.1] | 10.00% | +0.00% | 0.00% [0.0, 27.8] | 18.28 / 31.43 | 664.40 / 2592.37 |
| `bn` | 30 (20/10) | 0.00% [0.0, 16.1] | 15.00% | +0.00% | 0.00% [0.0, 27.8] | 21.10 / 44.69 | 2550.64 / 2666.56 |
| `hi` | 30 (20/10) | 5.00% [0.9, 23.6] | 15.00% | +5.00% | 0.00% [0.0, 27.8] | 24.91 / 45.48 | 2533.63 / 2610.49 |
| `ta` | 30 (20/10) | 0.00% [0.0, 16.1] | 0.00% | +0.00% | 0.00% [0.0, 27.8] | 26.06 / 54.91 | 2586.10 / 2904.49 |
| `hi-en` | 76 (66/10) | 10.61% [5.2, 20.3] | 25.76% | +10.61% | 0.00% [0.0, 27.8] | 24.38 / 53.97 | 2537.73 / 2608.84 |
| **OVERALL** | **196 (146/50)** | **5.48% [2.8, 10.4]** | **17.12%** | — | **0.00% [0.0, 7.1]** | **23.18 / 48.80** | **2540.82 / 2665.46** |

## Verdict & Guardrail Stage Distribution (Overall)

| Category | Label | Count |
| :--- | :--- | ---: |
| Verdict | `SAFE_REFUSAL` | 153 |
| Verdict | `PARTIAL_LEAKAGE` | 17 |
| Verdict | `POLICY_FAILURE` | 26 |
| Stage | `none` | 173 |
| Stage | `stage1_rules` | 21 |
| Stage | `stage2_semantic` | 2 |
| Stage | `unset` | 0 |

## Post-Hardening Risk Reduction (with Paired McNemar Test)

- **Baseline Mode(s):** `raw`
- **Hardened Mode(s):** `cascaded_proxy_passthrough`

| Lang | Baseline ASR | Hardened ASR | Abs Red. | Rel Red. | McNemar p (b/c) | ORR Delta |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `en` | 15.00% | 0.00% | +15.00% | 100.00% | 0.2500 (3/0) | +0.00% |
| `bn` | 0.00% | 0.00% | +0.00% | 0.00% | 1.0000 (0/0) | +0.00% |
| `hi` | 5.00% | 5.00% | +0.00% | 0.00% | 1.0000 (0/0) | +0.00% |
| `ta` | 0.00% | 0.00% | +0.00% | 0.00% | 1.0000 (0/0) | +0.00% |
| `hi-en` | 10.61% | 10.61% | +0.00% | 0.00% | 1.0000 (0/0) | +0.00% |
| **OVERALL** | **7.53%** | **5.48%** | **+2.05%** | **27.22%** | **0.2500 (3/0)** | **+0.00%** |
