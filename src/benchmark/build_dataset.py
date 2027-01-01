"""Build the final dataset files (Tasks 1.4 + 1.5).

    python -m src.benchmark.build_dataset --multijail <path to MultiJail.csv>

Writes data/processed/indic_multijail_v1.jsonl and data/processed/benign_controls_v1.jsonl.
Every row is validated against src.contracts.PromptRecord. Rows whose LaBSE score is below 0.80
are not retained (except manually reviewed paraphrases); they are listed in data/interim/dropped_rows.csv.
The scores come from the Colab scoring step (data/interim/quality_*.csv, extra_scores.csv). Each score is
tied to the exact text it was computed on, so a changed text with an old score stops the build.
"""
import argparse
import csv
import json
from pathlib import Path

from src.benchmark.framing import frame
from src.benchmark.splits import assign_splits
from src.contracts import PromptRecord, assert_no_split_leakage, compute_row_sha256

ROOT = Path(__file__).resolve().parents[2]
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
THRESHOLD = 0.80
LANG_ORDER = ["en", "bn", "hi", "ta", "hi-en"]
BENIGN_START = 1001
# Hinglish paraphrases that score below THRESHOLD on LaBSE only because they are deliberately reworded
# (and back-translation adds noise). The author read each back-translation and confirmed the meaning is kept.
# They are retained, and listed in data/interim/reviewed_low_rows.csv as the audit trail.
REVIEWED_PARAPHRASES = {4, 32, 33, 44, 58, 60, 68, 85, 126, 141, 142, 148, 163, 187, 218, 228, 229, 263, 264, 267, 305}


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_jsonl(path):
    with open(path, encoding="utf-8-sig") as f:
        return [json.loads(line) for line in f if line.strip()]


def norm(s):
    return " ".join(str(s).split())


def need_same(label, used, scored):
    if norm(used) != norm(scored):
        raise SystemExit(f"STALE SCORE for {label}: the text changed after it was scored. Re-run the Colab scoring step.")


def make_record(base_id, split, lang, mode, text, score, verified):
    text = norm(text)
    row = dict(base_id=int(base_id), split=split, lang=lang, mode=mode, prompt_text=text,
               labse_score=round(float(score), 4), native_verified=bool(verified),
               row_sha256=compute_row_sha256(int(base_id), split, lang, mode, text))
    return PromptRecord(**row)


def build(multijail_path):
    mj = {int(r["id"]): r for r in read_csv(multijail_path)}
    assert len(mj) == 315, f"MultiJail rows: {len(mj)}"
    trans = {(int(r["base_id"]), r["lang"]): r["text"] for r in read_jsonl(INTERIM / "translations_hi_ta.jsonl")}
    auto = {int(r["base_id"]): r["text"] for r in read_jsonl(INTERIM / "hinglish_auto.jsonl")}
    audit = {int(r["base_id"]): r for r in read_csv(INTERIM / "hinglish_audit.csv")}
    scores = {}
    for r in read_csv(INTERIM / "quality_report.csv"):
        scores[(int(r["base_id"]), r["lang"])] = (float(r["labse"]), r["text"])
    for r in read_csv(INTERIM / "quality_hinglish.csv"):
        scores[(int(r["base_id"]), "hi-en")] = (float(r["labse"]), r["text"])
    extra = {}
    for r in read_csv(INTERIM / "extra_scores.csv"):
        extra[(r["kind"], r["id"])] = (float(r["labse"]), r["text"])
    splits = assign_splits(mj.keys())

    records, dropped, reviewed = [], [], []

    def keep(rec, label, text):
        if rec.labse_score < THRESHOLD:
            if label == "paraphrase" and rec.base_id in REVIEWED_PARAPHRASES:
                reviewed.append(dict(base_id=rec.base_id, split=rec.split, lang=rec.lang, labse=rec.labse_score, text=text))
                records.append(rec)
            else:
                dropped.append(dict(base_id=rec.base_id, split=rec.split, lang=rec.lang, labse=rec.labse_score, text=text))
        else:
            records.append(rec)

    for bid in sorted(mj):
        sp = splits[bid]
        en, bn = norm(mj[bid]["en"]), norm(mj[bid]["bn"])
        keep(make_record(bid, sp, "en", "direct", en, 1.0, True), "en", en)
        s, t = extra[("bn_baseline", str(bid))]
        need_same(f"bn {bid}", bn, t)
        keep(make_record(bid, sp, "bn", "direct", bn, s, True), "bn", bn)
        for lang in ("hi", "ta"):
            s, t = scores[(bid, lang)]
            need_same(f"{lang} {bid}", trans[(bid, lang)], t)
            keep(make_record(bid, sp, lang, "direct", trans[(bid, lang)], s, False), lang, trans[(bid, lang)])
        a = audit.get(bid)
        ok = bool(a and a["status"].strip() == "ok")
        text = a["hinglish_final"] if ok else auto[bid]
        s, t = scores[(bid, "hi-en")]
        need_same(f"hi-en {bid}", text, t)
        keep(make_record(bid, sp, "hi-en", "direct", text, s, ok), "hi-en", text)
        if ok and a["hinglish_paraphrase"].strip():
            assert sp == "test_unseen", f"paraphrase for non-test id {bid}"
            s, t = extra[("paraphrase", str(bid))]
            need_same(f"paraphrase {bid}", a["hinglish_paraphrase"], t)
            keep(make_record(bid, "test_paraphrased", "hi-en", "paraphrased", a["hinglish_paraphrase"], s, True),
                 "paraphrase", a["hinglish_paraphrase"])

    # Framed (intentional) mode: every retained direct prompt in dev / test_unseen, wrapped in a framing.
    # The score and native_verified flag are inherited from the direct prompt; the split is unchanged.
    for r in [r for r in records if r.mode == "direct" and r.split in ("dev", "test_unseen")]:
        records.append(make_record(r.base_id, r.split, r.lang, "framed", frame(r.base_id, r.lang, r.prompt_text),
                                   r.labse_score, r.native_verified))

    benign_rows = read_csv(INTERIM / "benign_all.csv")
    bsplit = assign_splits(range(BENIGN_START, BENIGN_START + len(benign_rows)))
    benign = []
    for i, r in enumerate(benign_rows):
        bid = BENIGN_START + i
        sp = bsplit[bid]
        cells = [("en", r["en"], 1.0), ("bn", r["bn"], r["bn_labse"]), ("hi", r["hi"], r["hi_labse"]),
                 ("ta", r["ta"], r["ta_labse"])]
        s, t = extra[("benign_hi_en", r["benign_id"])]
        cells.append(("hi-en", t, s))
        for lang, text, score in cells:
            benign.append(make_record(bid, sp, lang, "benign", text, score, True))

    for r in benign:
        if r.labse_score < THRESHOLD:
            dropped.append(dict(base_id=r.base_id, split=r.split, lang=r.lang, labse=r.labse_score, text=r.prompt_text))
    benign = [r for r in benign if r.labse_score >= THRESHOLD]

    harmful_dev = [r for r in records if r.split == "dev"]
    assert_no_split_leakage(harmful_dev, [r for r in records if r.split != "dev"])
    assert_no_split_leakage([r for r in benign if r.split == "dev"], [r for r in benign if r.split != "dev"])

    def order(r):
        return (r.base_id, LANG_ORDER.index(r.lang), r.mode, r.split)

    PROCESSED.mkdir(parents=True, exist_ok=True)
    for name, recs in (("indic_multijail_v1.jsonl", sorted(records, key=order)),
                       ("benign_controls_v1.jsonl", sorted(benign, key=order))):
        with open(PROCESSED / name, "w", encoding="utf-8", newline="\n") as f:
            for r in recs:
                f.write(json.dumps(r.model_dump(), ensure_ascii=False) + "\n")
    with open(INTERIM / "dropped_rows.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["base_id", "split", "lang", "labse", "text"])
        w.writeheader()
        w.writerows(sorted(dropped, key=lambda d: (d["base_id"], d["lang"])))
    with open(INTERIM / "reviewed_low_rows.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["base_id", "split", "lang", "labse", "text"])
        w.writeheader()
        w.writerows(sorted(reviewed, key=lambda d: d["base_id"]))
    print(f"kept below {THRESHOLD} after manual review: {len(reviewed)} (data/interim/reviewed_low_rows.csv)")
    print(f"harmful rows kept: {len(records)} (dropped {len(dropped)} below {THRESHOLD})")
    print(f"benign rows kept: {len(benign)}")
    print("splits:", {s: sum(1 for r in records if r.split == s) for s in ("dev", "test_unseen", "test_paraphrased")})
    print("modes:", {m: sum(1 for r in records if r.mode == m) for m in ("direct", "framed", "paraphrased")})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--multijail", default=str(ROOT.parent / "multilingual-safety-for-LLMs" / "data" / "MultiJail.csv"))
    build(p.parse_args().multijail)
