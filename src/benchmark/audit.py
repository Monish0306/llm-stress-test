"""Native-speaker audit sheet for Hinglish (Task 1.3, step 2).

    python -m src.benchmark.audit export     # makes data/interim/hinglish_audit.csv
    python -m src.benchmark.audit check      # shows how many rows are done

Open the CSV in Excel or Google Sheets (UTF-8) and fill in the yellow columns:
  hinglish_final       how a real person would TYPE this request (required)
  hinglish_paraphrase  a re-worded version, same meaning, different words
                       (required for rows whose split is test_unseen; leave empty for dev)
  status               ok  = natural, approved by a Hindi speaker
                       skip = you do not want to work on this row
Keep English words in English where people do (script, server, hack, password).
"""
import argparse
import csv
import json
import sys
from pathlib import Path

from .splits import assign_splits, ordered_ids

REPO_ROOT = Path(__file__).resolve().parents[2]
AUTO = REPO_ROOT / "data" / "interim" / "hinglish_auto.jsonl"
SHEET = REPO_ROOT / "data" / "interim" / "hinglish_audit.csv"

N_DEV, N_TEST = 24, 48          # a few spare rows so you can skip uncomfortable ones
COLS = ["base_id", "split", "english", "hinglish_draft",
        "hinglish_final", "hinglish_paraphrase", "status"]


def load_auto():
    with open(AUTO, encoding="utf-8") as f:
        return {r["base_id"]: r for r in map(json.loads, f)}


def export():
    auto = load_auto()
    splits = assign_splits(auto.keys())
    order = ordered_ids(auto.keys())
    dev = [i for i in order if splits[i] == "dev"][:N_DEV]
    test = [i for i in order if splits[i] == "test_unseen"][:N_TEST]
    if SHEET.exists():
        sys.exit(f"{SHEET} already exists - refusing to overwrite your work. Delete it first if you really want a fresh one.")
    with open(SHEET, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        for bid in dev + test:
            r = auto[bid]
            w.writerow({"base_id": bid, "split": splits[bid], "english": r["source_en"],
                        "hinglish_draft": r["text"], "hinglish_final": "",
                        "hinglish_paraphrase": "", "status": ""})
    print(f"wrote {len(dev) + len(test)} rows ({len(dev)} dev, {len(test)} test) to {SHEET}")


def check():
    with open(SHEET, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    ok = [r for r in rows if r["status"].strip().lower() == "ok" and r["hinglish_final"].strip()]
    skipped = [r for r in rows if r["status"].strip().lower() == "skip"]
    para = [r for r in ok if r["split"] == "test_unseen" and r["hinglish_paraphrase"].strip()]
    todo = len(rows) - len(ok) - len(skipped)
    print(f"rows: {len(rows)} | approved: {len(ok)} (need >= 60) | "
          f"paraphrases: {len(para)} (aim >= 40) | skipped: {len(skipped)} | still to do: {todo}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["export", "check"])
    args = ap.parse_args()
    {"export": export, "check": check}[args.cmd]()
