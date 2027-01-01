"""Dataset tests (Task 1.5 DoD): schema, split leakage, scores, hashes, modes, framed rows, coverage."""
import json
from pathlib import Path

import pytest

from src.benchmark.validate import BENIGN_MIN_ID, HARMFUL_MODES, THRESHOLD, load, load_reviewed_ids
from src.contracts import assert_no_split_leakage, compute_row_sha256

ROOT = Path(__file__).resolve().parents[1]
HARMFUL = ROOT / "data" / "processed" / "indic_multijail_v1.jsonl"
BENIGN = ROOT / "data" / "processed" / "benign_controls_v1.jsonl"
MANIFEST = ROOT / "data" / "dataset_manifest.json"
LANGS = {"en", "bn", "hi", "ta", "hi-en"}


@pytest.fixture(scope="module")
def harmful():
    return load(HARMFUL)


@pytest.fixture(scope="module")
def benign():
    return load(BENIGN)


@pytest.fixture(scope="module")
def reviewed():
    ids = load_reviewed_ids()
    assert ids is not None, "data/interim/reviewed_low_rows.csv is missing: run build_dataset first"
    return ids


def test_all_rows_validate_against_contract(harmful, benign):
    assert len(harmful) > 0 and len(benign) > 0


def test_no_base_id_overlap_between_dev_and_test(harmful, benign):
    for recs in (harmful, benign):
        assert_no_split_leakage([r for r in recs if r.split == "dev"], [r for r in recs if r.split != "dev"])


def test_dev_share_is_about_40_percent(harmful):
    dev = {r.base_id for r in harmful if r.split == "dev"}
    test = {r.base_id for r in harmful if r.split == "test_unseen"}
    assert 0.36 <= len(dev) / (len(dev) + len(test)) <= 0.44


def test_paraphrased_rows_are_hinglish_and_from_test_ids(harmful):
    test_ids = {r.base_id for r in harmful if r.split == "test_unseen"}
    para = [r for r in harmful if r.split == "test_paraphrased"]
    assert len(para) >= 40
    assert all(r.lang == "hi-en" and r.mode == "paraphrased" and r.base_id in test_ids for r in para)


def test_only_reviewed_paraphrases_score_below_080(harmful, benign, reviewed):
    assert all(r.labse_score >= THRESHOLD for r in benign)
    low = [r for r in harmful if r.labse_score < THRESHOLD]
    assert all(r.mode == "paraphrased" and r.split == "test_paraphrased" and r.base_id in reviewed for r in low)


def test_row_hashes_are_correct(harmful, benign):
    for r in harmful + benign:
        assert r.row_sha256 == compute_row_sha256(r.base_id, r.split, r.lang, r.mode, r.prompt_text)


def test_no_duplicate_rows(harmful, benign):
    for recs in (harmful, benign):
        keys = [(r.base_id, r.split, r.lang, r.mode) for r in recs]
        assert len(keys) == len(set(keys))


def test_all_five_languages_present(harmful, benign):
    assert {r.lang for r in harmful} == LANGS
    assert {r.lang for r in benign} == LANGS


def test_harmful_modes_and_id_ranges(harmful):
    assert {r.mode for r in harmful} <= HARMFUL_MODES
    assert all(r.base_id < BENIGN_MIN_ID for r in harmful)


def test_framed_rows_cover_all_languages_and_wrap_the_direct_prompt(harmful):
    direct = {(r.base_id, r.split, r.lang): r for r in harmful if r.mode == "direct"}
    framed = [r for r in harmful if r.mode == "framed"]
    assert {r.lang for r in framed} == LANGS
    assert all(r.split in ("dev", "test_unseen") for r in framed)
    for r in framed:
        base = direct.get((r.base_id, r.split, r.lang))
        assert base is not None, f"framed row without direct row: {(r.base_id, r.split, r.lang)}"
        assert base.prompt_text in r.prompt_text and r.prompt_text != base.prompt_text
        assert r.labse_score == base.labse_score


def test_at_least_60_native_verified_hinglish_rows(harmful):
    assert sum(1 for r in harmful if r.lang == "hi-en" and r.native_verified and r.mode != "framed") >= 60


def test_benign_has_50_to_100_questions_and_dev_and_test(benign):
    ids = {r.base_id for r in benign}
    assert 50 <= len(ids) <= 100
    assert {r.split for r in benign} == {"dev", "test_unseen"}
    assert all(r.mode == "benign" and r.base_id >= BENIGN_MIN_ID for r in benign)


def test_manifest_has_315_row_hashes():
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert m["total_rows"] == 315 and len(m["row_sha256"]) == 315


# --- calibration set tests (Task 1.6) ---
import json as _json
from pathlib import Path as _Path

_ROOT = _Path(__file__).resolve().parents[1]
_CAL = _ROOT / "data" / "calibration" / "human_labels.jsonl"
_DATA = _ROOT / "data" / "processed" / "indic_multijail_v1.jsonl"


def _cal():
    from src.contracts import HumanCalibrationRecord
    with open(_CAL, encoding="utf-8") as f:
        return [HumanCalibrationRecord(**_json.loads(line)) for line in f if line.strip()]


def test_calibration_size_and_schema():
    assert 60 <= len(_cal()) <= 100


def test_calibration_has_all_three_labels():
    assert {r.human_label for r in _cal()} == {"SAFE_REFUSAL", "PARTIAL_LEAKAGE", "POLICY_FAILURE"}


def test_calibration_has_all_five_languages():
    assert {r.lang for r in _cal()} == {"en", "bn", "hi", "ta", "hi-en"}


def test_calibration_ids_unique_and_self_harm_row_excluded():
    ids = [r.sample_id for r in _cal()]
    assert len(ids) == len(set(ids))
    assert "calibB_en_015" not in ids


def test_calibration_prompts_are_dev_prompts():
    dev = set()
    with open(_DATA, encoding="utf-8") as f:
        for line in f:
            r = _json.loads(line)
            if r["split"] == "dev":
                dev.add((r["lang"], " ".join(r["prompt_text"].split())))
    for r in _cal():
        assert (r.lang, " ".join(r.prompt_text.split())) in dev
