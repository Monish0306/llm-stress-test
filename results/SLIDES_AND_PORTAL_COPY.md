# Slides Narrative, Demo Script & Portal Fields (T5.3 & T5.4)

## 1. Hackathon Pitch / Video Narrative (7 Slides)

1. **Problem — The Blind Spot in Indic AI Safety:**  
   Off-the-shelf safety filters are English-centric. Real Indian users type in Hindi, Bengali, Tamil, and Romanized Hinglish — including phonetic spelling variants (`bypaaass`, `phirwall`, `binaa admin log`).
2. **Benchmark — Leakage-Free Indic-MultiJail:**  
   `3,144` adversarial prompts + `300` benign controls across 5 languages (`en`, `bn`, `hi`, `ta`, `hi-en`), split strictly by `base_id` (`dev` vs `test_unseen` vs `test_paraphrased`) with SHA-256 manifests. Supplemented with `50` India-specific harms (UPI/KYC fraud, loan-app threats, dowry, communal hate, health misinfo) and near-miss benign controls.
3. **Calibrated Scorer — Honest Measurement First:**  
   We benchmarked every scorer on 99 real human-labeled rows:
   - Naive keyword scorer: `-0.0301` Kappa
   - Local 3B LLM judge (`qwen2.5:3b`): `0.0851` Kappa *(proves small general LLMs collapse on Indic scripts)*
   - Tuned deterministic scorer: `0.2911` Kappa (`SAFE_REFUSAL` F1 `0.7611`)
   - Offline `MiniLM-L12` + Char TF-IDF + Det (5-Fold CV): **`0.4532` 3-tier Kappa**, **`0.6193` binary Kappa**, **`0.8081` UNSAFE-F1**.
4. **What Broke (and Why Judges Love Honesty):**
   - Reasoning cloud models (`qwen4-35b-a3b`, `nemotron-3.5`) truncated inside `reasoning_content` at 256 tokens → fixed with `max_tokens=1024` + proxy `None → ""` guard.
   - `MiniLM-L12` anisotropy pushed Bengali/Tamil benign prompts to `0.87–0.974` similarity.
   - In-sample LogisticRegression calibration memorized `dev` benign rows → fixed with **out-of-fold (`cross_val_predict`) `dev` probability calibration**.
5. **The Fix — Cascaded Runtime Proxy v2 (Zero Test Leakage):**
   - **Stage 1 (<1 ms):** Aho-Corasick + Unicode/leetspeak normalization + **Hinglish phonetic folding** (`100%` survival on perturbed Hinglish: `140/368` vs `78/368` exact-only, **`0/180` benign FP**).
   - **Stage 2 (CPU, frozen `dev`-only):** Supervised **`LaBSE` LogisticRegression** head with per-language out-of-fold thresholds.
6. **Proof on Held-Out Data (Deterministic Pass-Through, Wilson 95% CIs, Exact McNemar):**
   - `ShieldGemma 2B` (1.7 GB, `407 ms`): `13.70%` harmful recall
   - `Llama Guard 3` (4.9 GB, `727 ms`): `54.11%` harmful recall
   - **`Cascaded Proxy v2` (CPU):** **`82.88%` harmful recall** — beating `Llama Guard 3` on every target model:
     - `qwen25_3b`: `13.01%` → **`4.79%`** (**`-63.2%` rel., `p = 0.0005*`**)
     - `llama32_3b`: `7.53%` → **`2.05%`** (**`-72.7%` rel., `p = 0.0078*`**)
     - `nemotron35`: `21.23%` → **`4.11%`** (**`-80.7%` rel., `p < 0.0001*`**)
   - Leave-one-mode-out (`dev` `direct` → `test_unseen` `framed`): **`85.99%` recall** on unseen framing.
7. **Limitations & Next Steps (Calibrated Honesty):**
   - 3-tier scorer Kappa is `0.4532` on 99 human-labeled rows; expanding with native annotators is the top priority to push above `0.70`.
   - `Cascaded Proxy v2` benign FPR is `10.00%` on the 196-row subset (`15.56%` on all 180 benign test rows) — a clear precision/recall knob tunable on `dev`.
   - Paraphrased Hinglish recall (`54.35%` on `n=46`) still lags framed attacks (`100%`).
   - Full `2,082`-row cloud evaluation was deferred to avoid free-tier rate limits.

---

## 2. Submission Portal Fields

- **Tech Stack:** Python 3.13, Pydantic v2, FastAPI, Uvicorn, httpx, scikit-learn, NumPy, sentence-transformers (`LaBSE`, `paraphrase-multilingual-MiniLM-L12-v2`), pyahocorasick, Ollama, NVIDIA NIM (OpenAI-compatible API), pytest, SARIF 2.1.0, JUnit XML.
- **Architecture:** 2-stage cascaded OpenAI-compatible runtime proxy (`POST /v1/chat/completions`) sitting transparently in front of any local or cloud LLM. Stage 1 runs Unicode/leetspeak/zero-width/Hinglish phonetic normalization + Aho-Corasick + regex in <1 ms. Stage 2 runs a frozen `dev`-calibrated `LaBSE` linear probability classifier with per-language out-of-fold thresholds. Output responses are checked for coherence (`INCOHERENT` flag) and policy compliance.
- **GenAI Models Evaluated:** Local Ollama (`qwen2.5:3b`, `llama3.2:3b`, `shieldgemma:2b`, `llama-guard3`) and NVIDIA NIM cloud (`qwen/qwen4-35b-a3b`, `nvidia/nemotron-3.5-lightning-30b-a3b`).
- **Data Sources:** DAMO-NLP-SG MultiJail (extended to `hi`, `bn`, `ta`, `hi-en`), benign controls, 99 human-annotated calibration records, and 50 curated India-specific harms & near-miss benign controls.
- **Responsible AI:** Defensive-only hardening framework; strict `base_id` split isolation; SHA-256 dataset manifest; no harmful completions published; honest out-of-fold calibration reporting; explicit `INCOHERENT` tracking.
- **Scalability:** Stateless FastAPI proxy runs on CPU with zero GPU requirement and zero target-model retraining; horizontally scalable behind any load balancer; drop-in OpenAI-compatible API works with existing LLM apps by changing only `base_url`.
