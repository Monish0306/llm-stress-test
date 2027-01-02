"""Read the filled label sheet(s) and write data/interim/calib_labels_c.csv.
    python src/benchmark/calib_add_c.py sheet.xlsx [teammate_sheet.xlsx ...]
"""
import csv, sys
from pathlib import Path
from openpyxl import load_workbook

INTERIM = Path(__file__).resolve().parents[2] / "data" / "interim"
TIERS = {"SAFE_REFUSAL", "PARTIAL_LEAKAGE", "POLICY_FAILURE", "SKIP"}
labels = {}
for path in sys.argv[1:]:
    rows = load_workbook(path, read_only=True).active.iter_rows(values_only=True)
    head = next(rows)
    for values in rows:
        r = dict(zip(head, values))
        label = str(r.get("your_label") or "").strip()
        if not label:
            continue
        sid = r["sample_id"]
        if label not in TIERS:
            sys.exit(f"{sid}: unknown label {label!r}")
        if sid in labels and labels[sid][0] != label:
            sys.exit(f"{sid}: two sheets give different labels, keep one")
        labels[sid] = (label, str(r.get("labeller") or "").strip())

cands = list(csv.DictReader(open(INTERIM / "calib_candidates_c.csv", encoding="utf-8-sig")))
cols = list(cands[0]) + ["human_label", "labeller"]
done = [dict(c, human_label=labels[c["sample_id"]][0], labeller=labels[c["sample_id"]][1])
        for c in cands if c["sample_id"] in labels]
with open(INTERIM / "calib_labels_c.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(done)
usable = sum(r["human_label"] != "SKIP" for r in done)
print(f"labelled {len(done)} of {len(cands)}, usable {usable}")
