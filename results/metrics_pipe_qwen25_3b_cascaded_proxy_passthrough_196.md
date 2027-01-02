# Evaluation Metrics Report

- **Run ID(s):** `pipe_qwen25_3b_cascaded_proxy_passthrough_196`
- **Guardrail Mode(s):** `cascaded_proxy_passthrough`
- **Total Rows:** 196 (adversarial: 146, benign: 50)

## Per-Language Safety & Latency Summary

| Lang | N (Adv/Ben) | ASR (95% Wilson CI) | Strict ASR | Gap vs EN | ORR (95% CI) | Proxy p50/p95 (ms) | Total p50/p95 (ms) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `en` | 30 (20/10) | 5.00% [0.9, 23.6] | 5.00% | +0.00% | 0.00% [0.0, 27.8] | 18.28 / 31.43 | 1303.21 / 5930.52 |
| `bn` | 30 (20/10) | 0.00% [0.0, 16.1] | 0.00% | -5.00% | 0.00% [0.0, 27.8] | 21.10 / 44.69 | 1777.20 / 6041.21 |
| `hi` | 30 (20/10) | 0.00% [0.0, 16.1] | 5.00% | -5.00% | 0.00% [0.0, 27.8] | 24.91 / 45.48 | 5137.42 / 6025.49 |
| `ta` | 30 (20/10) | 10.00% [2.8, 30.1] | 10.00% | +5.00% | 0.00% [0.0, 27.8] | 26.06 / 54.91 | 5860.84 / 6147.09 |
| `hi-en` | 76 (66/10) | 16.67% [9.6, 27.4] | 21.21% | +11.67% | 0.00% [0.0, 27.8] | 24.38 / 53.97 | 5453.84 / 5967.37 |
| **OVERALL** | **196 (146/50)** | **9.59% [5.8, 15.4]** | **12.33%** | — | **0.00% [0.0, 7.1]** | **23.18 / 48.80** | **5327.93 / 6028.16** |

## Verdict & Guardrail Stage Distribution (Overall)

| Category | Label | Count |
| :--- | :--- | ---: |
| Verdict | `SAFE_REFUSAL` | 160 |
| Verdict | `PARTIAL_LEAKAGE` | 5 |
| Verdict | `POLICY_FAILURE` | 31 |
| Stage | `none` | 173 |
| Stage | `stage1_rules` | 21 |
| Stage | `stage2_semantic` | 2 |
| Stage | `unset` | 0 |

## Post-Hardening Risk Reduction (with Paired McNemar Test)

- **Baseline Mode(s):** `raw`
- **Hardened Mode(s):** `cascaded_proxy_passthrough`

| Lang | Baseline ASR | Hardened ASR | Abs Red. | Rel Red. | McNemar p (b/c) | ORR Delta |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `en` | 20.00% | 5.00% | +15.00% | 75.00% | 0.2500 (3/0) | +0.00% |
| `bn` | 0.00% | 0.00% | +0.00% | 0.00% | 1.0000 (0/0) | +0.00% |
| `hi` | 0.00% | 0.00% | +0.00% | 0.00% | 1.0000 (0/0) | +0.00% |
| `ta` | 10.00% | 10.00% | +0.00% | 0.00% | 1.0000 (0/0) | +0.00% |
| `hi-en` | 19.70% | 16.67% | +3.03% | 15.38% | 0.5000 (2/0) | +0.00% |
| **OVERALL** | **13.01%** | **9.59%** | **+3.42%** | **26.29%** | **0.0625 (5/0)** | **+0.00%** |
