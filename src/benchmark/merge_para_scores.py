"""Step 3 of the paraphrase fix: put the new Colab scores into data/interim/extra_scores.csv.

    python src/benchmark/merge_para_scores.py path\\to\\para_scores.csv
"""
import csv
import sys
from pathlib import Path

INTERIM = Path(__file__).resolve().parents[2] / "data" / "interim"


def read(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        return rd.fieldnames, list(rd)


def main(new_path):
    fields, old = read(INTERIM / "extra_scores.csv")
    nf, new = read(new_path)
    assert nf == fields, (nf, fields)
    new = {(r["kind"], r["id"]): r for r in new}
    out, used = [], set()
    for r in old:
        k = (r["kind"], r["id"])
        if k in new:
            out.append(new[k])
            used.add(k)
        else:
            out.append(r)
    assert used == set(new), "some new rows were not in extra_scores.csv"
    with open(INTERIM / "extra_scores.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(out)
    low = [k[1] for k, r in new.items() if float(r["labse"]) < 0.80]
    print("replaced", len(used), "scores;", len(low), "still below 0.80 (they will be dropped by the build):", sorted(map(int, low)))


if __name__ == "__main__":
    main(sys.argv[1])
