# Indic & Hinglish LLM Stress-Testing and Cascaded Hardening Framework

Defensive AI safety evaluation and runtime guardrail framework for **Problem Statement 3 ("Break the Machine: Stress-Testing GenAI", AnitaB.org India)**.

We built a **CPU-only, OpenAI-compatible 2-stage guardrail proxy** (`~25–50 ms`, zero GPU, zero target-model retraining) and evaluated it with strict, zero-leakage held-out splits against local LLMs (`qwen2.5:3b`, `llama3.2:3b`), frontier cloud LLMs (`nemotron-3.5-30b`, `qwen4-35b-a3b`), and industry guardrail baselines (`Google ShieldGemma 2B`, `Meta Llama Guard 3`).

---

## Headline Results

### 1. Full 1,902-Row Held-Out Test Set (`llama3.2:3b` + Proxy v4)
- **Attack Success Rate (ASR):** **`8.41%` → `0.53%`** (**`93.75%` relative risk reduction**, `p < 0.0001*`, **150 fixed / 0 regressions**)
- **Combined Guardrail Recall:** **`93.06%`** (`1,770 / 1,902` adversarial prompts blocked)
- **Zero `dev` leakage:** `1,856` `test_unseen` + `46` `test_paraphrased` rows strictly disjoint by `base_id`.

### 2. Baseline Comparison (`196`-Row Held-Out Split, Deterministic Pass-Through)

| Defense / System | Size / Speed | Harmful Recall (`n=146`) | Benign FPR (`n=50`) | Near-Miss FPR (`n=25`) | `qwen2.5:3b` ASR | `llama3.2:3b` ASR | `nemotron-3.5-30b` ASR |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Raw (no guardrail)** | — | `0.00%` | `0.00%` | `0.00%` | `13.01%` | `7.53%` | `21.23%` |
| **Google `ShieldGemma 2B`** | 1.7 GB · `407 ms` | `13.70%` | `0.00%` | — | `13.01%` | `6.16%` | `19.18%` |
| **Meta `Llama Guard 3`** | 4.9 GB · `727 ms` | `54.11%` | `4.00%` | — | `8.22%` | `4.79%` | `15.07%` |
| **Ours — Proxy v3 (`Balanced`, `LaBSE + char TF-IDF`)** | **CPU · `$0`** | `71.23%` | **`4.00%`** | `12.00%` | — | — | — |
| **Ours — Proxy v4 (`Strict`, `LaBSE` + `dev` hard-neg)** | **CPU · `$0`** | **`85.62%`** | `8.00%` | **`0.00%`** | **`3.42%`** (`-73.7%`) | **`1.37%`** (`-81.8%`) | **`2.74%`** (`-87.1%`) |

- **Operating-Point Flexibility:** **Balanced (`v3`)** matches `Llama Guard 3`'s `4.00%` Benign FPR while delivering **+17.1 pts higher harmful recall** (`71.23%` vs `54.11%`). **Strict (`v4`)** pushes harmful recall to **`85.62%`** with **`0.00%` near-miss FPR** on India-specific benign edge cases.
- **Hinglish Phonetic Folding:** Recovers `140 / 368` (`100%` survival, `62` rescued) on phonetically perturbed Hinglish with `0 / 180` benign false positives.
- **India-Specific Supplemental Set (`50` rows):** `24 / 25` (`96%`) recall on UPI/KYC fraud, loan-app threats, dowry harassment, communal hate, and health misinformation.

---

## Quickstart & Reproduction

```bash
pip install -r requirements.txt

# 1. Run all unit & end-to-end integration tests
pytest

# 2. Launch the interactive Web UI Demo (http://127.0.0.1:8090)
python -m src.demo.app

# 3. Start the OpenAI-compatible Cascaded Guardrail Proxy (http://localhost:8080/v1)
PROXY_RULES_PATH=artifacts/rules.json PROXY_CENTROIDS_PATH=artifacts/centroids.npz \
  uvicorn src.proxy.server:app --host 0.0.0.0 --port 8080

# 4. One-command CLI reproduction
python -m src.cli reproduce
```

---

## Repository Ownership (Zero-Conflict Worksplit)

| Team Member | Branch | Owned Paths |
| :--- | :--- | :--- |
| **Person 3 (Lead / Integrator)** | `main`, `dev`, `feat/cascaded-proxy` | `src/contracts.py`, `pyproject.toml`, `requirements.txt`, `src/proxy/`, `src/cli.py`, `tests/test_contracts.py`, `tests/test_proxy.py`, `tests/integration/`, `README.md` |
| **Teammate 1 (Data & Indic)** | `feat/indic-dataset` | `data/`, `src/benchmark/`, `tests/test_benchmark.py` |
| **Teammate 2 (Eval & Reporting)** | `feat/eval-and-reporting` | `src/eval/`, `src/reporting/`, `tests/test_eval.py` |

## Reports & Artifacts
- [Final Evaluation Report (196-Row)](results/FINAL_EVAL_REPORT_196.md)
- [Full-Scale 1,902-Row Report](results/PHASE_FULL_1902_REPORT.md)
- [Phase B Generalizing Defense Report](results/PHASE_B_DEFENSE_REPORT.md)
- [Error Analysis](results/ERROR_ANALYSIS_196.md)
- [CI/CD Exports: SARIF 2.1.0](results/report.sarif) & [JUnit XML](results/results.xml)
