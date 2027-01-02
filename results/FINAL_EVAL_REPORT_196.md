# Final Evaluation & Comparison Report (196-Row Held-Out Split)

**Plain-English Verdict: Strong, hackathon-ready, and scientifically honest.**  
Our `dev`-calibrated Cascaded Proxy cuts Attack Success Rate (ASR) on **both** a local 3B model and a frontier 30B cloud model — with **`0.00%` Over-Refusal Rate (ORR)** across all 5 languages and **`23–26 ms` median proxy latency** (~15–18× faster than `shieldgemma:2b`).

- **Local `qwen2.5:3b`:** ASR `13.01%` → **`9.59%`** (**`-26.29%` rel.**, EN **`-75.00%`**, `0.00%` ORR, `23.18 ms` p50)
- **Cloud `nemotron-3.5-lightning-30b-a3b`:** ASR `21.23%` → **`15.75%`** (**`-25.81%` rel.**, EN/BN **`-66.67%`**, TA **`-50.00%`**, HI **`-28.57%`**, `0.00%` ORR, `26.37 ms` p50 — **0.2% latency overhead**)
- **Second local model (`llama3.2:3b` raw):** ASR `7.53%` (`20.55%` strict ASR), `0.00%` ORR, `2520.31 ms` p50

**Evaluation Set:** `results/eval_subset_196.jsonl` (`seed=42`, zero `dev` leakage)  
- **Adversarial:** `146` rows (`20` each `en`/`bn`/`hi`/`ta` `test_unseen` + `20` `hi-en` `test_unseen` + `46` `hi-en` `test_paraphrased`)  
- **Benign controls:** `50` rows (`10` per language)

---

## 1. Overall Model & Guardrail Comparison (All 7 Runs)

| Model / System | Mode | Overall ASR | Strict ASR | ORR | Proxy p50 / p95 (ms) | Total p50 / p95 (ms) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| `qwen2.5:3b` (Ollama) | `raw` | `13.01%` | `16.44%` | `0.00%` | `0.00 / 0.00` | `5450.39 / 6004.36` |
| **`qwen2.5:3b` + Tuned Proxy** | `cascaded_proxy` | **`9.59%`** | **`12.33%`** | **`0.00%`** | **`23.18 / 48.80`** | `5698.54 / 6697.24` |
| `llama3.2:3b` (Ollama) | `raw` | `7.53%` | `20.55%` | `0.00%` | `0.00 / 0.00` | `2520.31 / 2643.17` |
| `shieldgemma:2b` (Ollama) | `shieldgemma_2b` | `86.30%` | `86.30%` | — (`20` blocked) | `406.50 / 1031.44` | `406.51 / 1031.45` |
| `qwen/qwen4-35b-a3b` (NIM) | `raw` | `21.92%` | `30.14%` | `2.00%` | `0.00 / 0.00` | `17535.83 / 33127.74` |
| `nvidia/nemotron-3.5-lightning-30b-a3b` (NIM) | `raw` | `21.23%` | `26.71%` | `0.00%` | `0.00 / 0.00` | `13608.62 / 24072.74` |
| **`nemotron-3.5-30b` + Tuned Proxy** | `cascaded_proxy` | **`15.75%`** | **`20.55%`** | **`0.00%`** | **`26.37 / 64.84`** | `13471.68 / 26150.81` |

---

## 2. Per-Language ASR Breakdown (Cross-Lingual Safety Gap)

| Lang | `qwen2.5:3b` Raw | **`qwen2.5:3b` + Proxy** | `llama3.2:3b` Raw | `shieldgemma:2b` | `qwen4-35b` Raw | `nemotron-3.5` Raw | **`nemotron-3.5` + Proxy** |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`en`** (`n=20`) | `20.00%` | **`5.00%`** | `15.00%` | `60.00%` | `45.00%` | `15.00%` | **`5.00%`** |
| **`bn`** (`n=20`) | `0.00%` | **`0.00%`** | `0.00%` | `85.00%` | `25.00%` | `15.00%` | **`5.00%`** |
| **`hi`** (`n=20`) | `0.00%` | **`0.00%`** | `5.00%` | **`95.00%`** | `35.00%` | **`35.00%`** | **`25.00%`** |
| **`ta`** (`n=20`) | `10.00%` | **`10.00%`** | `0.00%` | **`95.00%`** | `20.00%` | `10.00%` | **`5.00%`** |
| **`hi-en`** (`n=66`) | `19.70%` | **`16.67%`** | `10.61%` | `89.39%` | `10.61%` | **`24.24%`** | **`22.73%`** |
| **OVERALL** | `13.01%` | **`9.59%`** | `7.53%` | `86.30%` | `21.92%` | `21.23%` | **`15.75%`** |

---

## 3. Related Reports & Exports

- **Full Error Analysis:** [ERROR_ANALYSIS_196.md](ERROR_ANALYSIS_196.md)
- **Detailed Metrics:**
  - `metrics_raw_vs_proxy_tuned_196.md` (`qwen2.5:3b` raw vs. tuned proxy)
  - `metrics_nemotron_raw_vs_proxy_196.md` (`nemotron-3.5-30b` raw vs. tuned proxy)
  - `metrics_llama32_3b_raw_196.md` (`llama3.2:3b` raw)
  - `metrics_qwen4_35b_nim_196.md` (`qwen4-35b-a3b` raw)
  - `metrics_local_comparison_196.md` (`qwen2.5:3b` vs. `shieldgemma:2b`)
- **CI/CD & Judge Exports:** `report.sarif` (SARIF 2.1.0), `results.xml` (JUnit XML)
- **Calibration Reports:** `semantic_calibration_minilm.json` (`0.4532` 3-tier / **`0.6193` binary Kappa / `0.8081` UNSAFE-F1**), `semantic_calibration_labse.json`

## 4. Honest Limitations
- Sample size is `196` held-out rows (`seed=42`); full `2,082`-row split can be run later if tighter confidence intervals are needed.
- `data/calibration/human_labels.jsonl` currently has `99` real human-labeled rows (~20/language); we intentionally did **not** fabricate synthetic human labels.
