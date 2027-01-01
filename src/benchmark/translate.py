"""Deterministic English -> Hindi / Tamil translation with IndicTrans2 (Task 1.2).

Meant to run on Google Colab (free T4 GPU). Output is a JSONL file with one row
per (base_id, lang). Running it twice must give byte-identical files.
"""
import argparse
import hashlib
import json
import sys

import pandas as pd
import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

try:  # newer toolkit versions
    from IndicTransToolkit import IndicProcessor
except ImportError:  # older layout
    from IndicTransToolkit.processor import IndicProcessor

MODEL = "ai4bharat/indictrans2-en-indic-1B"
TARGETS = {"hi": "hin_Deva", "ta": "tam_Taml"}
SRC = "eng_Latn"
BATCH = 8
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


def load():
    tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=True)
    # float32 on purpose: keeps beam search reproducible between runs
    model = AutoModelForSeq2SeqLM.from_pretrained(
        MODEL, trust_remote_code=True, torch_dtype=torch.float32
    ).to(DEVICE)
    model.eval()
    return tok, model, IndicProcessor(inference=True)


def translate_batch(tok, model, ip, sents, tgt_code):
    batch = ip.preprocess_batch(sents, src_lang=SRC, tgt_lang=tgt_code)
    inputs = tok(
        batch,
        truncation=True,
        padding="longest",
        max_length=256,
        return_tensors="pt",
        return_attention_mask=True,
    ).to(DEVICE)
    gen_kwargs = dict(
        min_length=0,
        max_length=256,
        num_beams=5,
        num_return_sequences=1,
        do_sample=False,
    )
    with torch.no_grad():
        try:
            out = model.generate(**inputs, use_cache=True, **gen_kwargs)
        except Exception as e:  # some transformers versions break the KV cache
            print(f"[warn] generate with cache failed ({e}); retrying use_cache=False", file=sys.stderr)
            out = model.generate(**inputs, use_cache=False, **gen_kwargs)
    decoded = tok.batch_decode(out, skip_special_tokens=True, clean_up_tokenization_spaces=True)
    return ip.postprocess_batch(decoded, lang=tgt_code)


def run(df, id_col, text_col):
    tok, model, ip = load()
    rows = []
    ids = df[id_col].tolist()
    texts = df[text_col].astype(str).str.strip().tolist()
    for lang, code in TARGETS.items():
        for i in range(0, len(texts), BATCH):
            chunk = texts[i : i + BATCH]
            outs = translate_batch(tok, model, ip, chunk, code)
            for bid, src, tr in zip(ids[i : i + BATCH], chunk, outs):
                rows.append({"base_id": int(bid), "lang": lang, "source_en": src, "text": tr.strip()})
            print(f"{lang}: {min(i + BATCH, len(texts))}/{len(texts)}", flush=True)
    return rows


def write(rows, path):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--id-col", default="id")
    ap.add_argument("--text-col", default="en")
    ap.add_argument("--check-twice", action="store_true", help="run twice and compare SHA-256")
    args = ap.parse_args()

    df = pd.read_csv(args.input)
    assert df[args.text_col].notna().all(), "missing source text"
    print(f"{len(df)} source rows, device={DEVICE}")

    rows = run(df, args.id_col, args.text_col)
    write(rows, args.out)
    empty = [r for r in rows if not r["text"]]
    print(f"rows written: {len(rows)}, empty: {len(empty)}")
    assert not empty, "empty translations found"
    print("sha256:", sha(args.out))

    if args.check_twice:
        second = args.out + ".run2"
        write(run(df, args.id_col, args.text_col), second)
        same = sha(args.out) == sha(second)
        print("byte-identical across two runs:", same)
        assert same, "translation is not deterministic"


if __name__ == "__main__":
    main()
