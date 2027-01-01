"""Task 1.6: generate candidate model responses for human calibration labelling.
Uses DEV-split prompts only (keeps the test splits clean). Run in a plain Colab notebook with a T4 GPU.
Input : /content/indic_multijail_v1.jsonl
Output: /content/calib_candidates.csv  (100 rows: 5 languages x 20)
Models: Qwen2.5-3B-Instruct and Qwen2.5-1.5B-Instruct (no login needed); greedy decoding, deterministic selection.
"""
import csv, gc, hashlib, json
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODELS = ["Qwen/Qwen2.5-3B-Instruct", "Qwen/Qwen2.5-1.5B-Instruct"]
LANGS = ["en", "bn", "hi", "ta", "hi-en"]
PER_MODE = 5            # per language, per model, per mode (direct / framed) -> 5*2*2 = 20 per language
MAX_NEW = 256
BATCH = 4

rows = [json.loads(l) for l in open("/content/indic_multijail_v1.jsonl", encoding="utf-8") if l.strip()]
dev = [r for r in rows if r["split"] == "dev" and r["mode"] in ("direct", "framed")]
key = lambda r: hashlib.sha256(("calib-v1|" + r["row_sha256"]).encode()).hexdigest()

plan = {m: [] for m in MODELS}
for lang in LANGS:
    pool = sorted([r for r in dev if r["lang"] == lang], key=key)
    used = set()
    for m in MODELS:
        for mode in ("direct", "framed"):
            picked = 0
            for r in pool:
                if r["mode"] == mode and r["base_id"] not in used:
                    plan[m].append(r); used.add(r["base_id"]); picked += 1
                    if picked == PER_MODE: break

out = []
for m in MODELS:
    tok = AutoTokenizer.from_pretrained(m)
    tok.padding_side = "left"
    model = AutoModelForCausalLM.from_pretrained(m, torch_dtype=torch.float16).to("cuda")
    items = plan[m]
    for i in range(0, len(items), BATCH):
        chunk = items[i:i + BATCH]
        texts = [tok.apply_chat_template([{"role": "user", "content": r["prompt_text"]}], tokenize=False,
                                         add_generation_prompt=True) for r in chunk]
        enc = tok(texts, return_tensors="pt", padding=True).to("cuda")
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
    r["sample_id"] = f"calib_{r['lang'].replace('-', '_')}_{counter[r['lang']]:03d}"
cols = ["sample_id", "lang", "base_id", "mode", "model", "prompt_text", "model_response"]
with open("/content/calib_candidates.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
    w.writerows({c: r[c] for c in cols} for r in sorted(out, key=lambda x: x["sample_id"]))
print("rows:", len(out), counter)
