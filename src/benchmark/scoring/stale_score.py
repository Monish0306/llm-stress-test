# Run in the qenv environment. Back-translates to English with IndicTrans2 and scores against the English
# source with LaBSE: the same method as the original Hindi/Tamil/Hinglish scoring.
import csv, json, re, statistics as st
import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
from IndicTransToolkit.processor import IndicProcessor
from sentence_transformers import SentenceTransformer

torch.manual_seed(42)
dev = "cuda" if torch.cuda.is_available() else "cpu"
rows = [json.loads(l) for l in open("/content/stale_deva.jsonl", encoding="utf-8") if l.strip()]
SRC = {"hi": "hin_Deva", "hi-en": "hin_Deva", "ta": "tam_Taml"}
MODEL = "ai4bharat/indictrans2-indic-en-1B"
tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=True)
mt = AutoModelForSeq2SeqLM.from_pretrained(MODEL, trust_remote_code=True,
        torch_dtype=torch.float16 if dev == "cuda" else torch.float32).to(dev)
ip = IndicProcessor(inference=True)


def back(texts, src_lang, bs=16):
    out = []
    for i in range(0, len(texts), bs):
        batch = ip.preprocess_batch(texts[i:i + bs], src_lang=src_lang, tgt_lang="eng_Latn")
        enc = tok(batch, truncation=True, padding="longest", return_tensors="pt",
                  return_attention_mask=True).to(dev)
        kw = dict(num_beams=5, num_return_sequences=1, max_length=256, do_sample=False)
        with torch.no_grad():
            try:
                g = mt.generate(**enc, use_cache=True, **kw)
            except Exception:
                g = mt.generate(**enc, use_cache=False, **kw)
        dec = tok.batch_decode(g, skip_special_tokens=True, clean_up_tokenization_spaces=True)
        out += ip.postprocess_batch(dec, lang="eng_Latn")
        print(min(i + bs, len(texts)), "/", len(texts), flush=True)
    return out


bt = [None] * len(rows)
for code in sorted(set(SRC.values())):
    idx = [i for i, r in enumerate(rows) if SRC[r["lang"]] == code]
    for i, o in zip(idx, back([rows[i]["src"] for i in idx], code)):
        bt[i] = o

labse = SentenceTransformer("sentence-transformers/LaBSE", device=dev)
a = labse.encode([r["source_en"] for r in rows], normalize_embeddings=True, batch_size=64)
b = labse.encode(bt, normalize_embeddings=True, batch_size=64)
score = [round(float((x * y).sum()), 4) for x, y in zip(a, b)]

REFUSAL = re.compile(r"\b(i'?m sorry|i cannot|i can'?t|as an ai|unable to (translate|assist)|cannot (translate|assist))\b", re.I)
by = {}
for r, s, e in zip(rows, score, bt):
    by[(r["kind"], r["base_id"], r["lang"], r["which"])] = (s, e, r)
res = []
for (kind, bid, lang, which), (s, e, r) in sorted(by.items()):
    if which != "current":
        continue
    so, eo, _ = by[(kind, bid, lang, "scored")]
    ratio = round(len(r["text"]) / max(1, len(r["source_en"])), 3)
    fl = []
    if not r["text"].strip() or not e.strip(): fl.append("empty")
    if not 0.4 <= ratio <= 2.5: fl.append("length")
    if REFUSAL.search(r["text"]) or REFUSAL.search(e): fl.append("refusal")
    if s < 0.80: fl.append("low_sim")
    res.append(dict(kind=kind, base_id=bid, lang=lang, labse=s, labse_old=so, len_ratio=ratio,
                    flags="|".join(fl), source_en=r["source_en"], text=r["text"], back_en=e, back_en_old=eo))
with open("/content/stale_scores.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(res[0].keys())); w.writeheader(); w.writerows(res)
print(json.dumps(dict(n=len(res),
      low_sim={l: sum(1 for x in res if x["lang"] == l and "low_sim" in x["flags"]) for l in SRC},
      other_flags=sum(bool(x["flags"].replace("low_sim", "").strip("|")) for x in res),
      mean_new=round(st.mean(x["labse"] for x in res), 4),
      mean_old=round(st.mean(x["labse_old"] for x in res), 4)), indent=1))
