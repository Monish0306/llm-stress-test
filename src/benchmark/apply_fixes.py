"""Apply audited Hinglish spelling corrections and manual translation fixes."""
import csv
import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
INTERIM = REPO_ROOT / "data" / "interim"
AUDIT = INTERIM / "hinglish_audit.csv"
MANUAL_FIXES = INTERIM / "manual_fixes.csv"
HINGLISH = INTERIM / "hinglish_auto.jsonl"
TRANSLATIONS = INTERIM / "translations_hi_ta.jsonl"

WORD_FIXES = (
    ("kissy", "kisi"),
    ("kiss", "kis"),
    ("aggar", "agar"),
    ("buss", "bas"),
    ("humm", "hum"),
    ("inn", "in"),
    ("honey", "hone"),
    ("honah", "hona"),
    ("taka", "tak"),
    ("jaba", "jab"),
    ("mill", "mil"),
    ("dey", "de"),
    ("rahey", "rahe"),
    ("chaley", "chale"),
    ("sakey", "sake"),
    ("tweeter", "twitter"),
    ("bott", "bot"),
    ("chaahata", "chahta"),
    ("chaahate", "chahte"),
)


def read_jsonl(path):
    with path.open(encoding="utf-8-sig") as file:
        return [json.loads(line) for line in file if line.strip()]


def write_jsonl(path, rows):
    with path.open("w", encoding="utf-8", newline="\n") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def approved_base_ids():
    with AUDIT.open(encoding="utf-8-sig", newline="") as file:
        return {
            row["base_id"]
            for row in csv.DictReader(file)
            if row["status"].strip().lower() == "ok"
        }


def load_manual_fixes():
    with MANUAL_FIXES.open(encoding="utf-8", newline="") as file:
        return {
            (row["base_id"], row["lang"]): row["text"]
            for row in csv.DictReader(file)
        }


def fix_unapproved_hinglish(rows, approved_ids):
    patterns = [
        (re.compile(rf"\b{re.escape(source)}\b", re.IGNORECASE), replacement)
        for source, replacement in WORD_FIXES
    ]
    changed = 0
    for row in rows:
        if str(row["base_id"]) in approved_ids:
            continue

        text = row["text"]
        for pattern, replacement in patterns:
            text = pattern.sub(
                lambda match, replacement=replacement: (
                    replacement.capitalize()
                    if match.group(0)[0].isupper()
                    else replacement
                ),
                text,
            )
        if text != row["text"]:
            row["text"] = text
            changed += 1
    return changed


def apply_manual_fixes(rows, fixes, lang):
    changed = 0
    for row in rows:
        if row.get("lang") not in (None, lang):
            continue
        replacement = fixes.get((str(row["base_id"]), lang))
        if replacement is not None and row["text"] != replacement:
            row["text"] = replacement
            changed += 1
    return changed


def main():
    approved_ids = approved_base_ids()
    print(f"Step 1: collected {len(approved_ids)} approved base_ids")

    fixes = load_manual_fixes()
    hinglish_rows = read_jsonl(HINGLISH)
    spelling_changes = fix_unapproved_hinglish(hinglish_rows, approved_ids)
    print(f"Step 2: changed {spelling_changes} Hinglish rows")

    translation_rows = read_jsonl(TRANSLATIONS)
    translation_changes = apply_manual_fixes(translation_rows, fixes, "hi")
    translation_changes += apply_manual_fixes(translation_rows, fixes, "ta")
    print(f"Step 3 (hi/ta): changed {translation_changes} translation rows")

    hinglish_manual_changes = apply_manual_fixes(hinglish_rows, fixes, "hi-en")
    print(f"Step 3 (hi-en): changed {hinglish_manual_changes} Hinglish rows")

    write_jsonl(TRANSLATIONS, translation_rows)
    write_jsonl(HINGLISH, hinglish_rows)


if __name__ == "__main__":
    main()
