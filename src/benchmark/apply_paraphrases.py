"""Step 1 of the paraphrase fix: read the reviewed sheet, put the approved new paraphrases into hinglish_audit.csv,
and write data/interim/para_rescore_in.csv (the rows to re-score in Colab).

    python src/benchmark/apply_paraphrases.py path\\to\\paraphrase_rewrite.xlsx
"""
import csv
import sys
from pathlib import Path

import openpyxl

INTERIM = Path(__file__).resolve().parents[2] / "data" / "interim"


def main(xlsx):
    ws = openpyxl.load_workbook(xlsx).active
    new = {}
    for row in list(ws.iter_rows(values_only=True))[1:]:
        bid, english, _final, _old, text, status = row[:6]
        if bid is None:
            continue
        if str(status or "").strip().lower() != "ok" or not str(text or "").strip():
            print("skipped (not ok):", bid)
            continue
        new[int(bid)] = " ".join(str(text).split())
    with open(INTERIM / "hinglish_audit.csv", encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        fields, rows = rd.fieldnames, list(rd)
    changed = []
    for r in rows:
        b = int(r["base_id"])
        if b in new:
            r["hinglish_paraphrase"] = new[b]
            changed.append((b, r["english"].strip(), new[b]))
    assert len(changed) == len(new), "some base_ids were not found in hinglish_audit.csv"
    with open(INTERIM / "hinglish_audit.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    with open(INTERIM / "para_rescore_in.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["base_id", "english", "text"])
        w.writerows(sorted(changed))
    print("updated", len(changed), "paraphrases; wrote data/interim/para_rescore_in.csv")


if __name__ == "__main__":
    main(sys.argv[1])
