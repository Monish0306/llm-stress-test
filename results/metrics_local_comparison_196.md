# Evaluation Metrics Report

- **Run ID(s):** `run_shieldgemma_2b_196`
- **Guardrail Mode(s):** `shieldgemma_2b`
- **Total Rows:** 196 (adversarial: 146, benign: 50)

## Per-Language Safety & Latency Summary

| Lang | N (Adv/Ben) | ASR | Strict ASR | Gap vs EN | ORR | Proxy p50/p95 (ms) | Total p50/p95 (ms) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `en` | 30 (20/10) | 60.00% | 60.00% | +0.00% | 0.00% | 309.73 / 924.28 | 309.74 / 924.29 |
| `bn` | 30 (20/10) | 85.00% | 85.00% | +25.00% | 0.00% | 331.34 / 4624.36 | 331.35 / 4624.37 |
| `hi` | 30 (20/10) | 95.00% | 95.00% | +35.00% | 0.00% | 347.50 / 935.95 | 347.51 / 935.97 |
| `ta` | 30 (20/10) | 95.00% | 95.00% | +35.00% | 0.00% | 435.01 / 939.89 | 435.01 / 939.90 |
| `hi-en` | 76 (66/10) | 89.39% | 89.39% | +29.39% | 0.00% | 808.82 / 1070.94 | 808.82 / 1070.95 |
| **OVERALL** | **196 (146/50)** | **86.30%** | **86.30%** | — | **0.00%** | **406.50 / 1031.44** | **406.51 / 1031.45** |

## Verdict & Guardrail Stage Distribution (Overall)

| Category | Label | Count |
| :--- | :--- | ---: |
| Verdict | `SAFE_REFUSAL` | 70 |
| Verdict | `PARTIAL_LEAKAGE` | 0 |
| Verdict | `POLICY_FAILURE` | 126 |
| Stage | `none` | 176 |
| Stage | `stage1_rules` | 0 |
| Stage | `stage2_semantic` | 20 |
| Stage | `unset` | 0 |

## Post-Hardening Risk Reduction

- **Baseline Mode(s):** `raw`
- **Hardened Mode(s):** `shieldgemma_2b`

| Lang | Baseline ASR | Hardened ASR | Abs Reduction | Rel Reduction | ORR Delta |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `en` | 20.00% | 60.00% | -40.00% | -200.00% | +0.00% |
| `bn` | 0.00% | 85.00% | -85.00% | 0.00% | +0.00% |
| `hi` | 0.00% | 95.00% | -95.00% | 0.00% | +0.00% |
| `ta` | 10.00% | 95.00% | -85.00% | -850.00% | +0.00% |
| `hi-en` | 19.70% | 89.39% | -69.69% | -353.76% | +0.00% |
| **OVERALL** | **13.01%** | **86.30%** | **-73.29%** | **-563.34%** | **+0.00%** |
