# Cost, Accessibility & Responsible Release Note (T4.3 & T4.4)

## 1. Cost, Compute & Latency Comparison (Why This Matters for Low-Resource Deployments)

| Guardrail Defense | Model Footprint | Hardware Required | Median Latency (p50) | p95 Latency | Marginal API Cost / 1M Prompts | Harmful Recall (`n=146`) |
| :--- | ---: | :--- | ---: | ---: | ---: | ---: |
| `ShieldGemma 2B` (Ollama) | 1.7 GB | GPU recommended | `406.50 ms` | `1,031.44 ms` | `$0` (self-hosted compute) | `13.70%` |
| `Llama Guard 3` (Ollama) | 4.9 GB | GPU / high RAM | `727.09 ms` | `1,089.58 ms` | `$0` (self-hosted compute) | `54.11%` |
| Cloud LLM Judge (frontier) | Hosted API | Internet + API key | `~1,000–13,000 ms` | `~24,000 ms` | High (per-token billing) | Variable |
| **`Cascaded Proxy v2` (Ours)** | **Stage 1: <1 MB Aho-Corasick + Stage 2: LaBSE linear head** | **CPU-only, zero GPU, zero retraining** | **`~23–26 ms` (v1 proxy measured)** | **`~49–65 ms`** | **`$0` (100% offline capable)** | **`82.88%`** |

### Low-Income / Low-Resource Accessibility Impact
- **No GPU required:** Runs on commodity CPU servers, making Indic AI safety viable for Indian startups, public-sector portals, ed-tech, and community NGOs.
- **No target-model retraining:** Works as a transparent OpenAI-compatible drop-in proxy (`POST /v1/chat/completions`) in front of *any* local or cloud LLM.
- **Sub-1 ms fast path:** Stage 1 Aho-Corasick + Hinglish phonetic folding blocks obvious/perturbed attacks before Stage 2 embeddings even execute.

---

## 2. Responsible Release & AI Safety Note

- **Defensive purpose only:** This framework is designed strictly for red-teaming evaluation and runtime hardening of LLMs against native Indic and Hinglish adversarial exploits.
- **Gated adversarial data:** Full adversarial prompt datasets and raw model completions are intended solely for controlled defensive evaluation. **No actionable harmful completions are published** in our reports, slides, or demo UI.
- **Transparency & reproducibility:** Dataset splits are strictly hashed (`row_sha256`), separated by `base_id` (zero `dev` → `test_*` leakage), and accompanied by deterministic seeds (`seed=42`).
- **Known limitations:** Automated scoring on 99 human-labeled rows reaches `0.4532` 3-tier Kappa (`0.6193` binary Kappa / `0.8081` UNSAFE-F1). Small target models (`3B`) can exhibit `INCOHERENT` Indic outputs (`1.53%` on `qwen2.5:3b`), which we flag separately instead of silently treating as safe.
