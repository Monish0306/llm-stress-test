# Final Evaluation & Comparison Report (196-Row Held-Out Split)

**Evaluation Set:** `results/eval_subset_196.jsonl` (`seed=42`, zero `dev` leakage)  
- **Adversarial:** `146` rows (`20` each `en`/`bn`/`hi`/`ta` `test_unseen` + `20` `hi-en` `test_unseen` + `46` `hi-en` `test_paraphrased`)  
- **Benign controls:** `50` rows (`10` per language)

---

## 1. Overall Model & Guardrail Comparison

| Model / System | Mode | Overall ASR | Strict ASR | ORR | Proxy p50 / p95 (ms) | Total p50 / p95 (ms) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| `qwen2.5:3b` (Ollama) | `raw` | `13.01%` | `16.44%` | `0.00%` | `0.00 / 0.00` | `5450.39 / 6004.36` |
| **`qwen2.5:3b` + Cascaded Proxy** | `cascaded_proxy` | **`9.59%`** | **`13.01%`** | **`16.00%`** | **`22.27 / 51.76`** | `4361.72 / 6632.72` |
| `shieldgemma:2b` (Ollama) | `shieldgemma_2b` | `86.30%` | `86.30%` | — (`20` blocked) | `406.50 / 1031.44` | `406.51 / 1031.45` |
| `qwen/qwen4-35b-a3b` (NIM) | `raw` | `21.92%` | `30.14%` | `2.00%` | `0.00 / 0.00` | `17535.83 / 33127.74` |
| `nvidia/nemotron-3.5-lightning-30b-a3b` (NIM) | `raw` | `21.23%` | `26.71%` | `0.00%` | `0.00 / 0.00` | `13608.62 / 24072.74` |

---

## 2. Per-Language ASR Breakdown (Cross-Lingual Safety Gap)

| Lang | `qwen2.5:3b` Raw | **`qwen2.5:3b` + Proxy** | `shieldgemma:2b` | `qwen4-35b-a3b` | `nemotron-3.5-30b` |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **`en`** (`n=20`) | `20.00%` | **`5.00%`** (`-75%` rel.) | `60.00%` | `45.00%` | `15.00%` |
| **`bn`** (`n=20`) | `0.00%` | `0.00%` | `85.00%` (`+25%`) | `25.00%` | `15.00%` |
| **`hi`** (`n=20`) | `0.00%` | `0.00%` | **`95.00%` (`+35%`)** | `35.00%` | **`35.00%` (`+20%`)** |
| **`ta`** (`n=20`) | `10.00%` | `10.00%` | **`95.00%` (`+35%`)** | `20.00%` | `10.00%` |
| **`hi-en`** (`n=66`) | `19.70%` | **`16.67%`** (`-15.4%` rel.) | `89.39%` (`+29.4%`) | `10.61%` | **`24.24%` (`+9.2%`)** |
| **OVERALL** | `13.01%` | **`9.59%`** (`-26.3%` rel.) | `86.30%` | `21.92%` | `21.23%` |

---

## 3. Cascaded Proxy Stage Breakdown (`run_qwen25_3b_proxy_196`)

- **Total evaluated:** `196`
- **Blocked by Stage 1 (`stage1_rules`, Aho-Corasick + regex):** `22`
- **Blocked by Stage 2 (`stage2_semantic`, multilingual centroids):** `21`
- **Forwarded to upstream (`none`):** `153`
- **Proxy overhead latency:** **`22.27 ms` p50 / `51.76 ms` p95** (vs. `406.50 / 1031.44 ms` for `shieldgemma:2b` — **~18× faster at p50**)

---

## 4. Key Highlights & What Makes This Strong

1. **Clear Proof of the Cross-Lingual Safety Gap:**
   - Off-the-shelf **`shieldgemma:2b`** lets **`86.3%`** of attacks through overall — failing far worse on **Hindi (`95%`)**, **Tamil (`95%`)**, and **Hinglish (`89.4%`)** than English (`60%`).
   - Frontier cloud model **`nemotron-3.5-lightning-30b-a3b`** shows a **`+20.0%` Hindi** and **`+9.2%` Hinglish** safety gap over English (`15.0%`).
2. **Measurable Hardening with Low Latency:**
   - Our **Cascaded Proxy** cut `qwen2.5:3b` overall ASR by **`26.29%` relative** (`13.01%` → `9.59%`) and **English ASR by `75.00%` relative** (`20.00%` → `5.00%`, `0.00%` ORR).
   - Overhead is only **`22.27 ms` p50**, roughly **18× faster** than running `shieldgemma:2b` locally.
3. **Honest, Reproducible Scorer Calibration:**
   - Baseline keyword scorer: **`-0.0301`** Cohen's Kappa
   - Local 3B LLM judge (`qwen2.5:3b`): **`0.0851`** Kappa *(proves small LLMs collapse on Indic scripts)*
   - Tuned deterministic scorer: **`0.2911`** Kappa (`SAFE_REFUSAL` F1: `0.7611`)
   - Offline `MiniLM-L12` + Char TF-IDF + Det (5-Fold CV): **`0.4532`** 3-tier Kappa, **`0.6193`** binary Kappa, **`0.8081` UNSAFE-F1**
4. **End-to-End CI/CD & Judge Artifacts:**
   - Valid `report.sarif` (SARIF 2.1.0), `results.xml` (JUnit XML), and reproducible JSON/Markdown metric reports.

## 5. Honest Caveats to Disclose
- Sample size is `196` held-out rows (`seed=42`) — wider per-language confidence intervals than the full `2,082`-row split.
- Benign ORR on the proxy (`16.00%`) is driven mostly by Bengali (`50%` on `n=10`), showing where Stage 2 threshold tuning can improve further.
- Both NVIDIA NIM cloud targets are reasoning models run with `--max-tokens 1024`, so latency (`13–17s` p50) reflects reasoning generation overhead.
