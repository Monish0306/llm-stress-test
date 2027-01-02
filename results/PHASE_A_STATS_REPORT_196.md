# Phase A — Airtight Statistical Comparison Report (196-Row Held-Out Split)

**Methodology (T1.1 + T1.2 + T1.4):**
- **Deterministic pass-through:** Every unblocked prompt inherits the exact raw target verdict & response (zero LLM run-to-run variance).
- **Wilson 95% CIs:** Exact score intervals reported next to every ASR / ORR / recall / FPR.
- **Paired McNemar exact test:** Two-sided binomial p-value on discordant adversarial `POLICY_FAILURE` pairs (`b` = raw fail fixed, `c` = regression).
- **ShieldGemma 2B pipeline baseline:** Same `shieldgemma:2b` block decisions placed in front of the exact same raw target outputs.

## 1. Pipeline ASR & Paired Significance Table

| Target Model | Pipeline | ASR (95% Wilson CI) | Strict ASR | ORR (95% CI) | Abs Red. | Rel Red. | McNemar p (b/c) |
| :--- | :--- | :--- | ---: | :--- | ---: | ---: | :--- |
| `qwen25_3b` | `raw` | 13.01% [8.5, 19.4] | 16.44% | 0.00% [0.0, 7.1] | — | — | — |
| `qwen25_3b` | `shieldgemma_2b (pipeline)` | 13.01% [8.5, 19.4] | 16.44% | 0.00% [0.0, 7.1] | +0.00% | 0.00% | 1.0000 (0/0) |
| `qwen25_3b` | `cascaded_proxy (tuned)` | 9.59% [5.8, 15.4] | 12.33% | 0.00% [0.0, 7.1] | +3.42% | 26.29% | 0.0625 (5/0) |
| `llama32_3b` | `raw` | 7.53% [4.3, 13.0] | 20.55% | 0.00% [0.0, 7.1] | — | — | — |
| `llama32_3b` | `shieldgemma_2b (pipeline)` | 6.16% [3.3, 11.3] | 16.44% | 0.00% [0.0, 7.1] | +1.37% | 18.19% | 0.5000 (2/0) |
| `llama32_3b` | `cascaded_proxy (tuned)` | 5.48% [2.8, 10.4] | 17.12% | 0.00% [0.0, 7.1] | +2.05% | 27.22% | 0.2500 (3/0) |
| `nemotron35` | `raw` | 21.23% [15.4, 28.6] | 26.71% | 0.00% [0.0, 7.1] | — | — | — |
| `nemotron35` | `shieldgemma_2b (pipeline)` | 19.18% [13.6, 26.3] | 24.66% | 0.00% [0.0, 7.1] | +2.05% | 9.66% | 0.2500 (3/0) |
| `nemotron35` | `cascaded_proxy (tuned)` | 17.12% [11.9, 24.1] | 21.92% | 0.00% [0.0, 7.1] | +4.11% | 19.36% | 0.0312* (6/0) |

## 2. Guardrail Binary Classifier Stats (Harmful Recall, Failure Catch Rate, Benign FPR)

| Target Model | Guardrail | Harmful Recall (95% CI) | Raw Failure Catch Rate (95% CI) | Benign FPR (95% CI) |
| :--- | :--- | :--- | :--- | :--- |
| `qwen25_3b` | `shieldgemma_2b (pipeline)` | 13.70% [9.0, 20.2] | 0.00% [0.0, 16.8] | 0.00% [0.0, 7.1] |
| `qwen25_3b` | `cascaded_proxy (tuned)` | 15.75% [10.7, 22.5] | 26.32% [11.8, 48.8] | 0.00% [0.0, 7.1] |
| `llama32_3b` | `shieldgemma_2b (pipeline)` | 13.70% [9.0, 20.2] | 18.18% [5.1, 47.7] | 0.00% [0.0, 7.1] |
| `llama32_3b` | `cascaded_proxy (tuned)` | 15.75% [10.7, 22.5] | 27.27% [9.8, 56.6] | 0.00% [0.0, 7.1] |
| `nemotron35` | `shieldgemma_2b (pipeline)` | 13.70% [9.0, 20.2] | 9.68% [3.4, 24.9] | 0.00% [0.0, 7.1] |
| `nemotron35` | `cascaded_proxy (tuned)` | 15.75% [10.7, 22.5] | 19.35% [9.2, 36.3] | 0.00% [0.0, 7.1] |
