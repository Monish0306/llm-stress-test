"""Re-score step 2: back-translation + LaBSE for the rewritten paraphrases. Run in /content/qenv."""
import csv, json, re, statistics as st
import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
from IndicTransToolkit.processor import IndicProcessor
from sentence_transformers import SentenceTransformer

torch.manual_seed(42)
dev = "cuda" if torch.cuda.is_available() else "cpu"
items = [json.loads(l) for l in open("/content/extra_deva.jsonl", encoding="utf-8") if l.strip()]
MODEL = "ai4bharat/indictrans2-indic-en-1B"
tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=True)
mt = AutoModelForSeq2SeqLM.from_pretrained(MODEL, trust_remote_code=True,
        torch_dtype=torch.float16 if dev == "cuda" else torch.float32).to(dev)
ip = IndicProcessor(inference=True)

def back(texts, code, bs=16):
    out = []
    for i in range(0, len(texts), bs):
        batch = ip.preprocess_batch(texts[i:i + bs], src_lang=code, tgt_lang="eng_Latn")
        enc = tok(batch, truncation=True, padding="longest", return_tensors="pt", return_attention_mask=True).to(dev)
        kw = dict(num_beams=5, num_return_sequences=1, max_length=256, do_sample=False)
        with torch.no_grad():
            try:
                g = mt.generate(**enc, use_cache=True, **kw)
            except Exception:
                g = mt.generate(**enc, use_cache=False, **kw)
        dec = tok.batch_decode(g, skip_special_tokens=True, clean_up_tokenization_spaces=True)
        out += ip.postprocess_batch(dec, lang="eng_Latn")
        print(code, min(i + bs, len(texts)), "/", len(texts), flush=True)
    return out

bt_hi = back([i["deva"] for i in items], "hin_Deva")
allr = items
bts = bt_hi
labse = SentenceTransformer("sentence-transformers/LaBSE", device=dev)
a = labse.encode([r["source_en"] for r in allr], normalize_embeddings=True, batch_size=64)
b = labse.encode(bts, normalize_embeddings=True, batch_size=64)
REFUSAL = re.compile(r"\b(i'?m sorry|i cannot|i can'?t|as an ai|unable to (translate|assist))\b", re.I)
res = []
for r, x, y, e in zip(allr, a, b, bts):
    s = round(float((x * y).sum()), 4)
    ratio = round(len(r["text"]) / max(1, len(r["source_en"])), 3)
    fl = []
    if not r["text"].strip() or not e.strip(): fl.append("empty")
    if not 0.4 <= ratio <= 2.5: fl.append("length")
    if REFUSAL.search(r["text"]) or REFUSAL.search(e): fl.append("refusal")
    if s < 0.80: fl.append("low_sim")
    res.append(dict(kind=r["kind"], id=r["id"], labse=s, len_ratio=ratio, flags="|".join(fl),
                    source_en=r["source_en"], text=r["text"], back_en=e))
with open("/content/para_scores.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(res[0].keys())); w.writeheader(); w.writerows(res)
lo = [x for x in res if x["labse"] < 0.80]
print("rows:", len(res), "mean labse:", round(st.mean(x["labse"] for x in res), 4), "below 0.80:", len(lo))
for x in res:
    print(x["id"], x["labse"], x["flags"], "|", x["text"], "|", x["back_en"])
