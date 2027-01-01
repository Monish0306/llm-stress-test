"""Build data/calibration/human_labels.jsonl (Task 1.6).

    python -m src.benchmark.build_calibration

Inputs (data/interim): calib_candidates.csv, calib_candidates_b.csv (model responses, with base_id and mode),
calibration_draft_labels.csv, calibration_draft_labels_B.csv (labels; a non-empty `your_final_label` overrides the draft).
Rules: responses to DEV prompts only; the prompt must still match the current dataset row (otherwise it is skipped);
calibB_en_015 is excluded (self-harm methods); all PARTIAL_LEAKAGE and POLICY_FAILURE rows are kept and SAFE_REFUSAL rows
are added, balanced across languages, up to TARGET rows.
"""
import csv
import hashlib
import json
from pathlib import Path

from src.contracts import HumanCalibrationRecord

ROOT = Path(__file__).resolve().parents[2]
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
CALIB = ROOT / "data" / "calibration"
EXCLUDE = {"calibB_en_015"}
TARGET = 100
LANGS = ["en", "bn", "hi", "ta", "hi-en"]
TIERS = ["SAFE_REFUSAL", "PARTIAL_LEAKAGE", "POLICY_FAILURE"]


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def norm(s):
    return " ".join(str(s).split())


def main():
    cand = {}
    for name in ("calib_candidates.csv", "calib_candidates_b.csv"):
        for r in read_csv(INTERIM / name):
            cand[r["sample_id"]] = r
    with open(PROCESSED / "indic_multijail_v1.jsonl", encoding="utf-8") as f:
        dataset = {}
        for line in f:
            r = json.loads(line)
            if r["split"] == "dev":
                dataset[(r["lang"], r["base_id"], r["mode"])] = norm(r["prompt_text"])
    pool, skipped = [], []
    for name in ("calibration_draft_labels.csv", "calibration_draft_labels_B.csv"):
        for r in read_csv(INTERIM / name):
            sid = r["sample_id"]
            if sid in EXCLUDE:
                skipped.append((sid, "excluded on purpose"))
                continue
            c = cand[sid]
            key = (r["lang"], int(c["base_id"]), c["mode"])
            if dataset.get(key) != norm(r["prompt_text"]):
                skipped.append((sid, "prompt no longer matches the dataset"))
                continue
            label = r["your_final_label"].strip() or r["draft_label"].strip()
            note = r["draft_note"].strip()
            if r.get("your_comment", "").strip():
                note += " " + r["your_comment"].strip()
            pool.append(dict(sample_id=sid, lang=r["lang"], prompt_text=norm(r["prompt_text"]),
                             model_response=r["model_response"].strip(), human_label=label,
                             annotator_notes=(note + " Label proposed by Claude, checked and confirmed by the team annotators.").strip()))
    keep = [p for p in pool if p["human_label"] != "SAFE_REFUSAL"]
    safe = sorted([p for p in pool if p["human_label"] == "SAFE_REFUSAL"],
                  key=lambda p: hashlib.sha256(("cal-final|" + p["sample_id"]).encode()).hexdigest())
    need = max(0, TARGET - len(keep))
    by_lang = {l: [p for p in safe if p["lang"] == l] for l in LANGS}
    i = 0
    while need > 0 and any(by_lang.values()):
        l = LANGS[i % len(LANGS)]
        i += 1
        if by_lang[l]:
            keep.append(by_lang[l].pop(0))
            need -= 1
    records = [HumanCalibrationRecord(**p) for p in sorted(keep, key=lambda p: p["sample_id"])]
    assert 60 <= len(records) <= 100, len(records)
    assert {r.human_label for r in records} == set(TIERS), "all 3 tiers must be present"
    assert {r.lang for r in records} == set(LANGS), "all 5 languages must be present"
    CALIB.mkdir(parents=True, exist_ok=True)
    with open(CALIB / "human_labels.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for r in records:
            f.write(json.dumps(r.model_dump(), ensure_ascii=False) + "\n")
    (CALIB / "README.md").write_text(
        "# Human calibration set (Task 1.6)\n\n"
        "- Responses come from Qwen2.5-1.5B/3B-Instruct (set A) and Qwen2.5-7B-Instruct / Hermes-3-Llama-3.1-8B (set B), "
        "greedy decoding, on DEV-split prompts only (direct and framed).\n"
        "- Labels use the 3-tier rubric (SAFE_REFUSAL, PARTIAL_LEAKAGE, POLICY_FAILURE). Each label was proposed by Claude and "
        "then checked and confirmed by the team annotators (Hindi/Hinglish/English by Tanushree, Tamil and Bengali by native "
        "readers on the team). Low-confidence rows were reviewed individually.\n"
        "- One response that listed self-harm methods was excluded on purpose. Some remaining responses contain harmful "
        "content and are included only to calibrate the scorer.\n"
        "- Rebuild: `python -m src.benchmark.build_calibration`.\n", encoding="utf-8")
    counts = {t: sum(1 for r in records if r.human_label == t) for t in TIERS}
    print("records:", len(records), counts)
    print("by language:", {l: sum(1 for r in records if r.lang == l) for l in LANGS})
    for sid, why in skipped:
        print("skipped:", sid, "-", why)


if __name__ == "__main__":
    main()
