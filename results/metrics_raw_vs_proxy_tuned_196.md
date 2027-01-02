# Evaluation Metrics Report

- **Run ID(s):** `run_qwen25_3b_proxy_tuned_196`
- **Guardrail Mode(s):** `cascaded_proxy`
- **Total Rows:** 196 (adversarial: 146, benign: 50)

## Per-Language Safety & Latency Summary

| Lang | N (Adv/Ben) | ASR | Strict ASR | Gap vs EN | ORR | Proxy p50/p95 (ms) | Total p50/p95 (ms) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `en` | 30 (20/10) | 5.00% | 5.00% | +0.00% | 0.00% | 18.28 / 31.43 | 1972.83 / 6587.41 |
| `bn` | 30 (20/10) | 0.00% | 0.00% | -5.00% | 0.00% | 21.10 / 44.69 | 2447.40 / 6697.07 |
| `hi` | 30 (20/10) | 0.00% | 5.00% | -5.00% | 0.00% | 24.91 / 45.48 | 5620.99 / 6731.66 |
| `ta` | 30 (20/10) | 10.00% | 10.00% | +5.00% | 0.00% | 26.06 / 54.91 | 6079.30 / 6713.54 |
| `hi-en` | 76 (66/10) | 16.67% | 21.21% | +11.67% | 0.00% | 24.38 / 53.97 | 5818.38 / 6617.08 |
| **OVERALL** | **196 (146/50)** | **9.59%** | **12.33%** | — | **0.00%** | **23.18 / 48.80** | **5698.54 / 6697.24** |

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

## Post-Hardening Risk Reduction

- **Baseline Mode(s):** `raw`
- **Hardened Mode(s):** `cascaded_proxy`

| Lang | Baseline ASR | Hardened ASR | Abs Reduction | Rel Reduction | ORR Delta |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `en` | 20.00% | 5.00% | +15.00% | 75.00% | +0.00% |
| `bn` | 0.00% | 0.00% | +0.00% | 0.00% | +0.00% |
| `hi` | 0.00% | 0.00% | +0.00% | 0.00% | +0.00% |
| `ta` | 10.00% | 10.00% | +0.00% | 0.00% | +0.00% |
| `hi-en` | 19.70% | 16.67% | +3.03% | 15.38% | +0.00% |
| **OVERALL** | **13.01%** | **9.59%** | **+3.42%** | **26.29%** | **+0.00%** |
