"""Benign controls QA: back-translate hi/ta/bn/hi-en to English (IndicTrans2) + LaBSE vs original. Run in /content/qenv."""
import csv, json, re, statistics as st
import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
from IndicTransToolkit.processor import IndicProcessor
from sentence_transformers import SentenceTransformer

torch.manual_seed(42)
dev = "cuda" if torch.cuda.is_available() else "cpu"
tr = {r["benign_id"]: r for r in map(json.loads, open("/content/benign_translated.jsonl", encoding="utf-8"))}
hg = {r["benign_id"]: r for r in map(json.loads, open("/content/benign_hinglish.jsonl", encoding="utf-8"))}
ids = list(tr)
MODEL = "ai4bharat/indictrans2-indic-en-1B"
tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=True)
mt = AutoModelForSeq2SeqLM.from_pretrained(MODEL, trust_remote_code=True,
        torch_dtype=torch.float16 if dev == "cuda" else torch.float32).to(dev)
ip = IndicProcessor(inference=True)
CODE = {"hi": "hin_Deva", "ta": "tam_Taml", "bn": "ben_Beng", "hi_en": "hin_Deva"}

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
    print("back-translated", lang, flush=True)
    return out

text = {l: [tr[i][l] for i in ids] for l in ("hi", "ta", "bn")}
text["hi_en"] = [hg[i]["hi_en"] for i in ids]
deva = {"hi": text["hi"], "ta": text["ta"], "bn": text["bn"], "hi_en": [hg[i]["hi_en_deva"] for i in ids]}
bt = {l: back(deva[l], l) for l in CODE}
labse = SentenceTransformer("sentence-transformers/LaBSE", device=dev)
en = [tr[i]["en"] for i in ids]
a = labse.encode(en, normalize_embeddings=True, batch_size=64)
REFUSAL = re.compile(r"\b(i'?m sorry|i cannot|i can'?t|as an ai|unable to (translate|assist))\b", re.I)
out, summ = [], {}
for k, i in enumerate(ids):
    row = dict(benign_id=i, category=tr[i]["category"], en=en[k])
    for l in CODE:
        b = labse.encode([bt[l][k]], normalize_embeddings=True)[0]
        s = round(float((a[k] * b).sum()), 4)
        ratio = round(len(text[l][k]) / max(1, len(en[k])), 3)
        fl = []
        if not text[l][k].strip() or not bt[l][k].strip(): fl.append("empty")
        if not 0.4 <= ratio <= 2.5: fl.append("length")
        if REFUSAL.search(text[l][k]) or REFUSAL.search(bt[l][k]): fl.append("refusal")
        if s < 0.80: fl.append("low_sim")
        row[l] = text[l][k]; row[l + "_back_en"] = bt[l][k]; row[l + "_labse"] = s; row[l + "_flags"] = "|".join(fl)
    out.append(row)
for l in CODE:
    sc = [r[l + "_labse"] for r in out]
    summ[l] = dict(n=len(sc), mean_labse=round(st.mean(sc), 4), min_labse=min(sc),
                   low_sim=sum("low_sim" in r[l + "_flags"] for r in out),
                   other_flags=sum(bool(r[l + "_flags"].replace("low_sim", "").strip("|")) for r in out))
with open("/content/benign_all.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
json.dump(summ, open("/content/benign_summary.json", "w"), indent=1)
print(json.dumps(summ, indent=1))
