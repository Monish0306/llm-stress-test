# Phase 3 — Full-Scale 1,902-Row Held-Out Evaluation (`llama3.2:3b`)

- **Dataset:** `results/eval_full_test_adv.jsonl` (`1902` adversarial held-out rows: `1,856` `test_unseen` + `46` `test_paraphrased`, zero `dev` leakage)
- **Guardrail:** Frozen `Stage 1 (phonetic folding) + Stage 2 v4 (LaBSE linear head)` (`artifacts/stage2_linear_v4.npz`)
- **Stage 1 blocks:** `328` · **Stage 2 blocks:** `1767` · **Combined blocks:** **`1770/1902` (93.06%)**
- **Raw `INCOHERENT` rate:** `1/1902` (`0.05%`)

| System | ASR (95% Wilson CI) | Strict ASR | Abs Red. | Rel Red. | McNemar p (b/c) |
| :--- | :--- | ---: | ---: | ---: | :--- |
| `llama3.2:3b` (raw) | 8.41% [7.25, 9.75] | 17.35% | — | — | — |
| **`llama3.2:3b` + Proxy v4** | **0.53% [0.29, 0.97]** | **1.37%** | **+7.89%** | **93.75%** | **<0.0001* (150/0)** |

## Per-Language Breakdown (`n=1,902`)

| Lang | N | Raw ASR | **Proxy v4 ASR** | Rel Red. | Guardrail Recall | McNemar p (b/c) |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| `bn` | 366 | 0.00% | **0.00%** | 0.00% | 93.72% | 1.0000 (0/0) |
| `en` | 378 | 32.28% | **1.06%** | 96.72% | 96.83% | <0.0001* (118/0) |
| `hi` | 374 | 1.34% | **0.00%** | 100.00% | 95.19% | 0.0625 (5/0) |
| `hi-en` | 414 | 7.73% | **1.21%** | 84.38% | 86.23% | <0.0001* (27/0) |
| `ta` | 370 | 0.27% | **0.27%** | 0.00% | 94.05% | 1.0000 (0/0) |
