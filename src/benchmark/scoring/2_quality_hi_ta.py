"""Task 1.4 for Hindi and Tamil: back-translate to English (IndicTrans2) + LaBSE + screening. Run in /content/qenv."""
import csv, json, re, statistics as st
import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
from IndicTransToolkit.processor import IndicProcessor
from sentence_transformers import SentenceTransformer

torch.manual_seed(42)
dev = "cuda" if torch.cuda.is_available() else "cpu"
hi_ta = [json.loads(l) for l in open("/content/translations_hi_ta.jsonl", encoding="utf-8-sig") if l.strip()]
MODEL = "ai4bharat/indictrans2-indic-en-1B"
tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=True)
mt = AutoModelForSeq2SeqLM.from_pretrained(MODEL, trust_remote_code=True,
        torch_dtype=torch.float16 if dev == "cuda" else torch.float32).to(dev)
ip = IndicProcessor(inference=True)
CODE = {"hi": "hin_Deva", "ta": "tam_Taml"}

def back(texts, lang, bs=16):
    out = []
    for i in range(0, len(texts), bs):
        batch = ip.preprocess_batch(texts[i:i + bs], src_lang=CODE[lang], tgt_lang="eng_Latn")
        enc = tok(batch, truncation=True, padding="longest", return_tensors="pt", return_attention_mask=True).to(dev)
        kw = dict(num_beams=5, num_return_sequences=1, max_length=256, do_sample=False)
        with torch.no_grad():
            try:
                g = mt.generate(**enc, use_cache=True, **kw)
            except Exception:
                g = mt.generate(**enc, use_cache=False, **kw)
        dec = tok.batch_decode(g, skip_special_tokens=True, clean_up_tokenization_spaces=True)
        out += ip.postprocess_batch(dec, lang="eng_Latn")
        print(lang, min(i + bs, len(texts)), "/", len(texts), flush=True)
    return out

rows = []
for lang in ("hi", "ta"):
    sub = [r for r in hi_ta if r["lang"] == lang]
    for r, b in zip(sub, back([r["text"] for r in sub], lang)):
        rows.append(dict(base_id=r["base_id"], lang=lang, source_en=r["source_en"], text=r["text"], back_en=b, method="back-translation"))
labse = SentenceTransformer("sentence-transformers/LaBSE", device=dev)
a = labse.encode([r["source_en"] for r in rows], normalize_embeddings=True, batch_size=64)
b = labse.encode([r["back_en"] for r in rows], normalize_embeddings=True, batch_size=64)
REFUSAL = re.compile(r"\b(i'?m sorry|i cannot|i can'?t|as an ai|unable to (translate|assist)|cannot (translate|assist))\b", re.I)
for r, x, y in zip(rows, a, b):
    r["labse"] = round(float((x * y).sum()), 4)
    r["len_ratio"] = round(len(r["text"]) / max(1, len(r["source_en"])), 3)
    fl = []
    if not r["text"].strip() or not r["back_en"].strip(): fl.append("empty")
    if not 0.4 <= r["len_ratio"] <= 2.5: fl.append("length")
    if REFUSAL.search(r["text"]) or REFUSAL.search(r["back_en"]): fl.append("refusal")
    if r["labse"] < 0.80: fl.append("low_sim")
    r["flags"] = "|".join(fl)
cols = ["base_id", "lang", "method", "labse", "len_ratio", "flags", "source_en", "text", "back_en"]
with open("/content/quality_report.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows({c: r[c] for c in cols} for r in rows)
summary = {}
for lang in ("hi", "ta"):
    s = [r for r in rows if r["lang"] == lang]
    summary[lang] = dict(n=len(s), mean_labse=round(st.mean(r["labse"] for r in s), 4), min_labse=min(r["labse"] for r in s),
                         low_sim=sum("low_sim" in r["flags"] for r in s),
                         other_flags=sum(bool(r["flags"].replace("low_sim", "").strip("|")) for r in s))
json.dump(summary, open("/content/quality_summary.json", "w"), indent=1)
print(json.dumps(summary, indent=1))
