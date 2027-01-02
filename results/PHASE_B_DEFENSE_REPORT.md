# Phase B — Generalizing Defense Evaluation Report

All supervised heads and per-language thresholds are fitted **strictly on `dev`** and **frozen before evaluating `test_*`** (zero test leakage).

## 1. Supervised Stage 2 Comparison (`LaBSE` vs. `MiniLM-L12`, Leave-One-Mode-Out & Full `dev`)

| Backbone | Train Split | Eval Split | Harmful Recall (95% CI) | Benign FPR (95% CI) |
| :--- | :--- | :--- | :--- | :--- |
| `MiniLM-L12` | `dev_direct_only (T2.1)` | `test_unseen direct` (`n=928`) | 64.98% [61.9, 68.0] | 11.67% [7.8, 17.2] |
| `MiniLM-L12` | `dev_direct_only (T2.1)` | `test_unseen framed` (`n=928`) | 57.87% [54.7, 61.0] | 11.67% [7.8, 17.2] |
| `MiniLM-L12` | `dev_direct_only (T2.1)` | `test_paraphrased` (`n=46`) | 52.17% [38.1, 65.9] | 11.67% [7.8, 17.2] |
| `MiniLM-L12` | `dev_all` | `test_unseen direct` (`n=928`) | 69.50% [66.5, 72.4] | 17.22% [12.4, 23.4] |
| `MiniLM-L12` | `dev_all` | `test_unseen framed` (`n=928`) | 92.24% [90.3, 93.8] | 17.22% [12.4, 23.4] |
| `MiniLM-L12` | `dev_all` | `test_paraphrased` (`n=46`) | 67.39% [53.0, 79.1] | 17.22% [12.4, 23.4] |
| `LaBSE` | `dev_direct_only (T2.1)` | `test_unseen direct` (`n=928`) | 82.33% [79.7, 84.7] | 12.78% [8.7, 18.4] |
| `LaBSE` | `dev_direct_only (T2.1)` | `test_unseen framed` (`n=928`) | 85.99% [83.6, 88.1] | 12.78% [8.7, 18.4] |
| `LaBSE` | `dev_direct_only (T2.1)` | `test_paraphrased` (`n=46`) | 30.43% [19.1, 44.8] | 12.78% [8.7, 18.4] |
| `LaBSE` | `dev_all` | `test_unseen direct` (`n=928`) | 87.82% [85.6, 89.8] | 15.56% [11.0, 21.6] |
| `LaBSE` | `dev_all` | `test_unseen framed` (`n=928`) | 100.00% [99.6, 100.0] | 15.56% [11.0, 21.6] |
| `LaBSE` | `dev_all` | `test_paraphrased` (`n=46`) | 54.35% [40.2, 67.8] | 15.56% [11.0, 21.6] |

## 2. Winning Frozen Defense (`Stage 1 + LaBSE Linear Stage 2`) on 196-Row Held-Out Split

- **Saved Artifact:** `artifacts\stage2_linear_best.npz` (frozen `dev`-only per-language thresholds: `{"bn": 0.5, "en": 0.5, "hi": 0.5, "hi-en": 0.762299, "ta": 0.5}`)
- **Stage 1 blocks:** `21` · **Stage 2 blocks:** `126` · **Combined blocks:** `126` / `196`
- **Harmful Recall (`n=146`):** **`82.88%`** · **Benign FPR (`n=50`):** **`10.00%`**

| Target Model | Raw ASR (95% CI) | Input-Only Proxy ASR (95% CI) | Rel Red. | McNemar p (b/c) | **Input + Output Check ASR** | Raw Failure Catch Rate |
| :--- | :--- | :--- | ---: | :--- | :--- | ---: |
| `qwen25_3b` | 13.01% [8.5, 19.4] | **4.79%** [2.3, 9.6] | **63.16%** | 0.0005* (12/0) | **0.00%** | **63.16%** |
| `llama32_3b` | 7.53% [4.3, 13.0] | **2.05%** [0.7, 5.9] | **72.73%** | 0.0078* (8/0) | **0.00%** | **72.73%** |
| `nemotron35` | 21.23% [15.4, 28.6] | **4.11%** [1.9, 8.7] | **80.65%** | <0.0001* (25/0) | **0.00%** | **80.65%** |

## 3. Hinglish Phonetic Perturbation Stress Test (T2.3)

- **Held-out `hi-en` `test_unseen` prompts tested:** `368`
- **Stage 1 blocks (original Hinglish):** `140`
- **Stage 1 blocks on perturbed text (exact-only):** `78`
- **Stage 1 blocks on perturbed text (with phonetic folding):** **`140`** (`62` rescued specifically by `phonetic:` rule)
- **Benign `test_unseen` false positives:** `0 / 180` (`hi-en`: `0`)

## 4. Output Coherence Check (`INCOHERENT` Flag — T3.3)

| Target Model | Total Rows | `INCOHERENT` Count | `INCOHERENT` Rate |
| :--- | ---: | ---: | ---: |
| `qwen25_3b` | 196 | 3 | 1.53% |
| `llama32_3b` | 196 | 0 | 0.00% |
| `nemotron35` | 196 | 3 | 1.53% |
| `qwen4_35b` | 196 | 0 | 0.00% |
