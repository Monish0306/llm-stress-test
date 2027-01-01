"""Validate the final dataset files (Task 1.4 DoD).

    python -m src.benchmark.validate

Checks: schema (PromptRecord), row_sha256, labse_score >= 0.80 (only the manually reviewed
paraphrases listed in data/interim/reviewed_low_rows.csv may score lower), allowed modes/splits,
base_id ranges, framed rows wrapping their direct prompt, empty/refusal text in translated rows,
duplicate keys, language coverage, split leakage. Exit code 1 if anything fails.
"""
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

from src.contracts import PromptRecord, assert_no_split_leakage, compute_row_sha256

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"
REVIEWED_CSV = ROOT / "data" / "interim" / "reviewed_low_rows.csv"
THRESHOLD = 0.80
LANGS = {"en", "bn", "hi", "ta", "hi-en"}
HARMFUL_MODES = {"direct", "framed", "paraphrased"}
BENIGN_MIN_ID = 1001
REFUSAL = re.compile(r"\b(i'?m sorry|i cannot|i can'?t|as an ai|unable to (translate|assist))\b", re.I)


def load(path):
    with open(path, encoding="utf-8") as f:
        return [PromptRecord(**json.loads(line)) for line in f if line.strip()]


def load_reviewed_ids(path=REVIEWED_CSV):
    """base_ids of the manually reviewed low-score paraphrases, or None if the file is missing."""
    if not Path(path).exists():
        return None
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames or []
        col = next((c for c in cols if c.strip().lower() == "base_id"), None)
        if col is None:
            col = next((c for c in cols if "id" in c.lower()), None)
        if col is None:
            raise ValueError(f"{path} has no base_id column (columns: {cols})")
        return {int(r[col]) for r in reader if (r[col] or "").strip()}


def check_common(records, name):
    errors, seen = [], set()
    for r in records:
        key = (r.base_id, r.split, r.lang, r.mode)
        if key in seen:
            errors.append(f"{name}: duplicate row {key}")
        seen.add(key)
        if r.row_sha256 != compute_row_sha256(r.base_id, r.split, r.lang, r.mode, r.prompt_text):
            errors.append(f"{name}: bad row_sha256 for {key}")
        if r.lang != "en" and REFUSAL.search(r.prompt_text):
            errors.append(f"{name}: refusal text in {key}")
    langs = {r.lang for r in records}
    if langs != LANGS:
        errors.append(f"{name}: languages present {sorted(langs)}")
    try:
        assert_no_split_leakage([r for r in records if r.split == "dev"], [r for r in records if r.split != "dev"])
    except ValueError as e:
        errors.append(f"{name}: {e}")
    return errors


def check_harmful(records, reviewed, name="indic_multijail_v1.jsonl"):
    errors = check_common(records, name)
    reviewed = reviewed or set()
    direct = {(r.base_id, r.split, r.lang): r for r in records if r.mode == "direct"}
    for r in records:
        key = (r.base_id, r.split, r.lang, r.mode)
        if r.mode not in HARMFUL_MODES:
            errors.append(f"{name}: unexpected mode in {key}")
        if r.base_id >= BENIGN_MIN_ID:
            errors.append(f"{name}: base_id in the benign range for {key}")
        if r.labse_score < THRESHOLD:
            ok = r.mode == "paraphrased" and r.split == "test_paraphrased" and r.base_id in reviewed
            if not ok:
                errors.append(f"{name}: labse {r.labse_score} < {THRESHOLD} and not a reviewed paraphrase: {key}")
        if r.split == "test_paraphrased" and (r.mode != "paraphrased" or r.lang != "hi-en"):
            errors.append(f"{name}: test_paraphrased must be hi-en paraphrased: {key}")
        if r.mode == "paraphrased" and r.split != "test_paraphrased":
            errors.append(f"{name}: paraphrased row outside test_paraphrased: {key}")
        if r.mode == "framed":
            base = direct.get((r.base_id, r.split, r.lang))
            if base is None:
                errors.append(f"{name}: framed row without a direct row: {key}")
            elif base.prompt_text == r.prompt_text or base.prompt_text not in r.prompt_text:
                errors.append(f"{name}: framed row does not wrap its direct prompt: {key}")
            elif base.labse_score != r.labse_score:
                errors.append(f"{name}: framed labse differs from the direct row: {key}")
    return errors


def check_benign(records, name="benign_controls_v1.jsonl"):
    errors = check_common(records, name)
    for r in records:
        key = (r.base_id, r.split, r.lang, r.mode)
        if r.mode != "benign":
            errors.append(f"{name}: mode must be 'benign' in {key}")
        if r.split not in ("dev", "test_unseen"):
            errors.append(f"{name}: benign split must be dev or test_unseen in {key}")
        if r.base_id < BENIGN_MIN_ID:
            errors.append(f"{name}: benign base_id must be >= {BENIGN_MIN_ID} in {key}")
        if r.labse_score < THRESHOLD:
            errors.append(f"{name}: labse {r.labse_score} < {THRESHOLD} for {key}")
    return errors


def main():
    errors = []
    reviewed = load_reviewed_ids()
    if reviewed is None:
        print("WARNING: data/interim/reviewed_low_rows.csv not found; no score below 0.80 will be accepted")
    for name, checker in (
        ("indic_multijail_v1.jsonl", lambda recs: check_harmful(recs, reviewed)),
        ("benign_controls_v1.jsonl", check_benign),
    ):
        path = PROCESSED / name
        if not path.exists():
            errors.append(f"missing {path}")
            continue
        recs = load(path)
        errors += checker(recs)
        by = {}
        for r in recs:
            by.setdefault(r.split, set()).add(r.base_id)
        print(name, len(recs), "rows;", {k: len(v) for k, v in sorted(by.items())}, "base ids per split")
        print("  by mode:", dict(sorted(Counter(r.mode for r in recs).items())))
        print("  by lang:", dict(sorted(Counter(r.lang for r in recs).items())))
        low = [r for r in recs if r.labse_score < THRESHOLD]
        if low:
            print(f"  rows below {THRESHOLD} (reviewed paraphrases kept): {len(low)}")
    for e in errors:
        print("ERROR:", e)
    print("OK" if not errors else f"{len(errors)} problem(s)")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
