"""List every row whose current text differs from the text its score was computed on (read-only).

    python -m src.benchmark.check_stale

Same comparison as build_dataset.need_same, but it reports all mismatches instead of stopping at the first.
Writes data/interim/stale_rows.csv.
"""
import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INTERIM = ROOT / "data" / "interim"


def norm(s):
    return " ".join(str(s).split())


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_jsonl(path):
    with open(path, encoding="utf-8-sig") as f:
        return [json.loads(line) for line in f if line.strip()]


def main():
    trans = {(int(r["base_id"]), r["lang"]): r["text"] for r in read_jsonl(INTERIM / "translations_hi_ta.jsonl")}
    auto = {int(r["base_id"]): r["text"] for r in read_jsonl(INTERIM / "hinglish_auto.jsonl")}
    audit = {int(r["base_id"]): r for r in read_csv(INTERIM / "hinglish_audit.csv")}
    scored = {}
    for r in read_csv(INTERIM / "quality_report.csv"):
        scored[(int(r["base_id"]), r["lang"])] = r["text"]
    for r in read_csv(INTERIM / "quality_hinglish.csv"):
        scored[(int(r["base_id"]), "hi-en")] = r["text"]
    extra = {(r["kind"], r["id"]): r["text"] for r in read_csv(INTERIM / "extra_scores.csv")}

    stale = []

    def compare(kind, bid, lang, current, old):
        if old is None:
            stale.append((kind, bid, lang, "(no score found)", current))
        elif norm(current) != norm(old):
            stale.append((kind, bid, lang, old, current))

    for bid in sorted(auto):
        for lang in ("hi", "ta"):
            compare("direct", bid, lang, trans[(bid, lang)], scored.get((bid, lang)))
        a = audit.get(bid)
        ok = bool(a and a["status"].strip() == "ok")
        compare("direct", bid, "hi-en", a["hinglish_final"] if ok else auto[bid], scored.get((bid, "hi-en")))
        if ok and a["hinglish_paraphrase"].strip():
            compare("paraphrase", bid, "hi-en", a["hinglish_paraphrase"], extra.get(("paraphrase", str(bid))))

    with open(INTERIM / "stale_rows.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["kind", "base_id", "lang", "scored_text", "current_text"])
        w.writerows(stale)
    print("stale rows:", len(stale), dict(Counter((k, l) for k, _, l, _, _ in stale)))
    for kind, bid, lang, old, cur in stale[:40]:
        print(f"\n[{kind} {lang} {bid}]\n  scored : {old}\n  current: {cur}")
    if len(stale) > 40:
        print(f"\n... {len(stale) - 40} more in data/interim/stale_rows.csv")


if __name__ == "__main__":
    main()
