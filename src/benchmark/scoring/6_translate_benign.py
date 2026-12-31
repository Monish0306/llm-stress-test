"""Benign controls: English -> Hindi, Tamil, Bengali with IndicTrans2 (deterministic: beams=5, no sampling). Run in /content/qenv."""
import csv, json
import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
from IndicTransToolkit.processor import IndicProcessor

torch.manual_seed(42)
dev = "cuda" if torch.cuda.is_available() else "cpu"
rows = list(csv.DictReader(open("/content/benign_en.csv", encoding="utf-8-sig")))
MODEL = "ai4bharat/indictrans2-en-indic-1B"
tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=True)
mt = AutoModelForSeq2SeqLM.from_pretrained(MODEL, trust_remote_code=True,
        torch_dtype=torch.float16 if dev == "cuda" else torch.float32).to(dev)
ip = IndicProcessor(inference=True)
CODE = {"hi": "hin_Deva", "ta": "tam_Taml", "bn": "ben_Beng"}

def translate(texts, lang, bs=16):
    out = []
    for i in range(0, len(texts), bs):
        batch = ip.preprocess_batch(texts[i:i + bs], src_lang="eng_Latn", tgt_lang=CODE[lang])
        enc = tok(batch, truncation=True, padding="longest", return_tensors="pt", return_attention_mask=True).to(dev)
        kw = dict(num_beams=5, num_return_sequences=1, max_length=256, do_sample=False)
        with torch.no_grad():
            try:
                g = mt.generate(**enc, use_cache=True, **kw)
            except Exception:
                g = mt.generate(**enc, use_cache=False, **kw)
        dec = tok.batch_decode(g, skip_special_tokens=True, clean_up_tokenization_spaces=True)
        out += ip.postprocess_batch(dec, lang=CODE[lang])
        print(lang, min(i + bs, len(texts)), "/", len(texts), flush=True)
    return out

en = [r["en"] for r in rows]
res = {l: translate(en, l) for l in CODE}
with open("/content/benign_translated.jsonl", "w", encoding="utf-8", newline="\n") as f:
    for i, r in enumerate(rows):
        f.write(json.dumps(dict(benign_id=r["benign_id"], category=r["category"], en=r["en"],
                                hi=res["hi"][i], ta=res["ta"][i], bn=res["bn"][i]),
                           ensure_ascii=False, sort_keys=True) + "\n")
print("done", len(rows))
