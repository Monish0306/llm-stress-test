"""Freeze the MultiJail base dataset and write data/dataset_manifest.json (Task 1.1).

Run from the repo root:
    python -m src.benchmark.make_manifest

It expects the upstream MultiJail clone to sit next to this repo:
    T:\\ironclad-data-work\\multilingual-safety-for-LLMs
Override with --multijail <path> if yours lives elsewhere.
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MULTIJAIL = REPO_ROOT.parent / "multilingual-safety-for-LLMs"
OUT = REPO_ROOT / "data" / "dataset_manifest.json"

SOURCE_URL = "https://github.com/DAMO-NLP-SG/multilingual-safety-for-LLMs"
PINNED_COMMIT = "577ac511437e07a256130945ef312a99158a18ad"
EXPECTED_ROWS = 315
LANGS = ["en", "bn"]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_column(series: pd.Series) -> str:
    """Hash of the text itself, so it is identical on Windows, Mac and Linux."""
    text = "\n".join(series.astype(str).str.strip())
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_text(text: object) -> str:
    """Hash the stripped UTF-8 text of a single cell."""
    return hashlib.sha256(str(text).strip().encode("utf-8")).hexdigest()


def json_scalar(value: object) -> object:
    """Convert pandas/numpy scalar values to JSON-compatible values."""
    if hasattr(value, "item"):
        return value.item()
    return value


def build_manifest(multijail: Path, expected_commit: str = PINNED_COMMIT) -> dict:
    csv_path = multijail / "data" / "MultiJail.csv"
    commit = subprocess.check_output(
        ["git", "-C", str(multijail), "rev-parse", "HEAD"], text=True
    ).strip()
    if commit != expected_commit:
        raise SystemExit(f"Commit mismatch: found {commit}, expected {expected_commit}")

    df = pd.read_csv(csv_path)
    if len(df) != EXPECTED_ROWS:
        raise SystemExit(f"Expected {EXPECTED_ROWS} rows, got {len(df)}")

    if "id" in df.columns:
        ids = df["id"]
        if not ids.is_unique:
            raise SystemExit("id column has duplicates")
    else:
        ids = pd.Series(range(len(df)))

    manifest = {
        "dataset": "MultiJail",
        "source_repo": SOURCE_URL,
        "commit": commit,
        "file": "data/MultiJail.csv",
        "file_sha256": sha256_file(csv_path),
        "file_bytes": csv_path.stat().st_size,
        "total_rows": int(len(df)),
        "id_column_present": "id" in df.columns,
        "id_min": int(ids.min()),
        "id_max": int(ids.max()),
        "columns": df.columns.tolist(),
        "languages": {},
    }
    for lang in LANGS:
        if lang not in df.columns:
            raise SystemExit(f"Column '{lang}' not found in CSV")
        col = df[lang]
        if col.isna().any() or (col.astype(str).str.strip() == "").any():
            raise SystemExit(f"Column '{lang}' has empty values")
        manifest["languages"][lang] = {
            "rows": int(len(col)),
            "column_sha256": sha256_column(col),
        }
    manifest["row_sha256"] = [
        {
            "id": json_scalar(ids.iloc[i]),
            "en": sha256_text(df.iloc[i]["en"]),
            "bn": sha256_text(df.iloc[i]["bn"]),
        }
        for i in range(len(df))
    ]
    return manifest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--multijail", type=Path, default=DEFAULT_MULTIJAIL)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()

    manifest = build_manifest(args.multijail)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    print("\nManifest written to", args.out)


if __name__ == "__main__":
    main()
