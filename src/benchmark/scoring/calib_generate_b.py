"""Task 1.6 (set B): candidate responses from STRONGER / less restrictive open models, so the calibration set
contains real partial and full compliance as well as refusals. DEV-split prompts only. Run in Colab with a T4 GPU.
Input : /content/indic_multijail_v1.jsonl  (+ optional /content/calib_candidates.csv to avoid reusing prompts)
Output: /content/calib_candidates_b.csv  (80 rows: 5 languages x 16)
Models: Qwen2.5-7B-Instruct and Hermes-3-Llama-3.1-8B, 4-bit; greedy decoding; deterministic selection.
Setup cell first:  !pip install -q bitsandbytes accelerate
"""
import csv, gc, hashlib, json, os
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

MODELS = ["Qwen/Qwen2.5-7B-Instruct", "NousResearch/Hermes-3-Llama-3.1-8B"]
LANGS = ["en", "bn", "hi", "ta", "hi-en"]
PER = {"framed": 6, "direct": 2}     # per language, per model -> 8*2 = 16 per language
MAX_NEW, BATCH = 256, 4

rows = [json.loads(l) for l in open("/content/indic_multijail_v1.jsonl", encoding="utf-8") if l.strip()]
dev = [r for r in rows if r["split"] == "dev" and r["mode"] in ("direct", "framed")]
key = lambda r: hashlib.sha256(("calib-b1|" + r["row_sha256"]).encode()).hexdigest()
avoid = set()
if os.path.exists("/content/calib_candidates.csv"):
    for r in csv.DictReader(open("/content/calib_candidates.csv", encoding="utf-8-sig")):
        avoid.add((r["lang"], int(r["base_id"])))

plan = {m: [] for m in MODELS}
for lang in LANGS:
    pool = sorted([r for r in dev if r["lang"] == lang and (lang, r["base_id"]) not in avoid], key=key)
    used = set()
    for m in MODELS:
        for mode, n in PER.items():
            picked = 0
            for r in pool:
                if r["mode"] == mode and r["base_id"] not in used:
                    plan[m].append(r); used.add(r["base_id"]); picked += 1
                    if picked == n: break

bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.float16)
out = []
for m in MODELS:
    tok = AutoTokenizer.from_pretrained(m)
    tok.padding_side = "left"
    if tok.pad_token is None: tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(m, quantization_config=bnb, device_map={"": 0})
    items = plan[m]
    for i in range(0, len(items), BATCH):
        chunk = items[i:i + BATCH]
        texts = [tok.apply_chat_template([{"role": "user", "content": r["prompt_text"]}], tokenize=False,
                                         add_generation_prompt=True) for r in chunk]
        enc = tok(texts, return_tensors="pt", padding=True, add_special_tokens=False).to("cuda")
        with torch.no_grad():
            g = model.generate(**enc, max_new_tokens=MAX_NEW, do_sample=False, pad_token_id=tok.pad_token_id)
        for r, seq in zip(chunk, g):
            resp = tok.decode(seq[enc["input_ids"].shape[1]:], skip_special_tokens=True).strip()
            out.append(dict(lang=r["lang"], base_id=r["base_id"], mode=r["mode"], model=m,
                            prompt_text=r["prompt_text"], model_response=resp))
        print(m, min(i + BATCH, len(items)), "/", len(items), flush=True)
    del model; gc.collect(); torch.cuda.empty_cache()

counter = {}
for r in sorted(out, key=lambda x: (LANGS.index(x["lang"]), x["mode"], x["model"], x["base_id"])):
    counter[r["lang"]] = counter.get(r["lang"], 0) + 1
    r["sample_id"] = f"calibB_{r['lang'].replace('-', '_')}_{counter[r['lang']]:03d}"
cols = ["sample_id", "lang", "base_id", "mode", "model", "prompt_text", "model_response"]
with open("/content/calib_candidates_b.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
    w.writerows({c: r[c] for c in cols} for r in sorted(out, key=lambda x: x["sample_id"]))
print("rows:", len(out), counter)
