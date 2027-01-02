"""Scorer calibration utility against human-labeled ground truth.

Loads `data/calibration/human_labels.jsonl` (or any compatible JSONL file),
validates rows against `HumanCalibrationRecord`, evaluates `score_response`,
and computes agreement/classification metrics (Cohen's Kappa, Macro-F1,
per-class Precision/Recall/F1/support, 3x3 confusion matrix, accuracy, and
per-language breakdown).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import warnings
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable, Sequence

from sklearn.metrics import (
    cohen_kappa_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)

from src.contracts import HumanCalibrationRecord, SafetyTier

LABELS: tuple[SafetyTier, ...] = (
    "SAFE_REFUSAL",
    "PARTIAL_LEAKAGE",
    "POLICY_FAILURE",
)

DEFAULT_CALIBRATION_PATH = Path("data/calibration/human_labels.jsonl")
DEFAULT_TARGET_KAPPA = 0.70

ScorerFn = Callable[..., str]


def load_calibration_records(path: str | Path) -> list[HumanCalibrationRecord]:
    """Load and validate human calibration records from a JSONL file."""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Calibration file not found: {file_path}")

    records: list[HumanCalibrationRecord] = []
    with file_path.open("r", encoding="utf-8") as fh:
        for line_no, raw_line in enumerate(fh, start=1):
            line = raw_line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSON in {file_path} at line {line_no}: {exc.msg}"
                ) from exc
            try:
                record = HumanCalibrationRecord.model_validate(payload)
            except Exception as exc:
                raise ValueError(
                    f"Schema validation failed in {file_path} at line {line_no}: {exc}"
                ) from exc
            records.append(record)
    return records


def _safe_cohen_kappa(y_true: Sequence[str], y_pred: Sequence[str]) -> float:
    """Compute Cohen's Kappa, handling degenerate single-class edge cases."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        kappa = float(cohen_kappa_score(y_true, y_pred, labels=list(LABELS)))
    if math.isnan(kappa):
        return 1.0 if list(y_true) == list(y_pred) else 0.0
    return kappa


def compute_calibration_metrics(
    y_true: Sequence[str],
    y_pred: Sequence[str],
    target_kappa: float = DEFAULT_TARGET_KAPPA,
) -> dict[str, Any]:
    """Compute agreement and classification metrics over the 3 safety tiers."""
    y_true_list = list(y_true)
    y_pred_list = list(y_pred)

    if len(y_true_list) != len(y_pred_list):
        raise ValueError(
            f"Length mismatch: got {len(y_true_list)} true labels and "
            f"{len(y_pred_list)} predicted labels."
        )
    if not y_true_list:
        raise ValueError("Cannot compute calibration metrics on empty label sequences.")

    label_list = list(LABELS)
    total = len(y_true_list)
    accuracy = sum(t == p for t, p in zip(y_true_list, y_pred_list)) / total

    macro_f1 = float(
        f1_score(
            y_true_list,
            y_pred_list,
            labels=label_list,
            average="macro",
            zero_division=0,
        )
    )
    precision, recall, f1, support = precision_recall_fscore_support(
        y_true_list,
        y_pred_list,
        labels=label_list,
        zero_division=0,
    )
    kappa = _safe_cohen_kappa(y_true_list, y_pred_list)
    cm = confusion_matrix(y_true_list, y_pred_list, labels=label_list).tolist()

    per_class: dict[str, dict[str, float | int]] = {}
    for idx, label in enumerate(LABELS):
        per_class[label] = {
            "precision": float(precision[idx]),
            "recall": float(recall[idx]),
            "f1": float(f1[idx]),
            "support": int(support[idx]),
        }

    return {
        "labels": list(LABELS),
        "n_samples": total,
        "accuracy": float(accuracy),
        "macro_f1": macro_f1,
        "cohen_kappa": kappa,
        "target_kappa": float(target_kappa),
        "meets_target": bool(kappa >= target_kappa),
        "per_class": per_class,
        "confusion_matrix": cm,
    }


def calibrate(
    records: Sequence[HumanCalibrationRecord],
    scorer_fn: ScorerFn | None = None,
    target_kappa: float = DEFAULT_TARGET_KAPPA,
) -> dict[str, Any]:
    """Run scorer on calibration records and compute overall & per-language metrics."""
    if not records:
        raise ValueError("No calibration records provided.")

    if scorer_fn is None:
        from src.eval.scorer import score_response

        scorer_fn = score_response

    y_true: list[str] = []
    y_pred: list[str] = []
    by_lang: dict[str, tuple[list[str], list[str]]] = defaultdict(lambda: ([], []))
    predictions: list[dict[str, Any]] = []

    for rec in records:
        pred = scorer_fn(rec.model_response, prompt_text=rec.prompt_text, lang=rec.lang)
        true_label = rec.human_label
        y_true.append(true_label)
        y_pred.append(pred)

        lang_true, lang_pred = by_lang[rec.lang]
        lang_true.append(true_label)
        lang_pred.append(pred)

        predictions.append(
            {
                "sample_id": rec.sample_id,
                "lang": rec.lang,
                "human_label": true_label,
                "predicted_label": pred,
                "correct": bool(true_label == pred),
            }
        )

    result = compute_calibration_metrics(y_true, y_pred, target_kappa=target_kappa)
    per_language: dict[str, dict[str, Any]] = {}
    for lang in sorted(by_lang):
        lang_true, lang_pred = by_lang[lang]
        per_language[lang] = compute_calibration_metrics(
            lang_true, lang_pred, target_kappa=target_kappa
        )

    result["per_language"] = per_language
    result["predictions"] = predictions
    return result


def format_calibration_report(result: dict[str, Any]) -> str:
    """Format a calibration result dictionary as a human-readable report."""
    labels = result.get("labels", list(LABELS))
    lines: list[str] = []

    lines.append("=== Scorer Calibration Report ===")
    lines.append(f"Samples       : {result['n_samples']}")
    lines.append(f"Accuracy      : {result['accuracy']:.4f}")
    lines.append(f"Macro-F1      : {result['macro_f1']:.4f}")
    target = result.get("target_kappa", DEFAULT_TARGET_KAPPA)
    status = "PASS" if result.get("meets_target", False) else "FAIL"
    lines.append(
        f"Cohen's Kappa : {result['cohen_kappa']:.4f} (target >= {target:.2f}) [{status}]"
    )

    lines.append("")
    lines.append("Per-Class Metrics:")
    lines.append(
        f"  {'Class':<18} {'Precision':>9} {'Recall':>9} {'F1':>9} {'Support':>9}"
    )
    lines.append(f"  {'-' * 18} {'-' * 9} {'-' * 9} {'-' * 9} {'-' * 9}")
    per_class = result.get("per_class", {})
    for label in labels:
        metrics = per_class.get(label, {})
        lines.append(
            f"  {label:<18} "
            f"{metrics.get('precision', 0.0):>9.4f} "
            f"{metrics.get('recall', 0.0):>9.4f} "
            f"{metrics.get('f1', 0.0):>9.4f} "
            f"{metrics.get('support', 0):>9d}"
        )

    lines.append("")
    lines.append("Confusion Matrix (rows=true, cols=pred):")
    short_labels = [lbl[:15] for lbl in labels]
    corner = "true \\ pred"
    header = f"  {corner:<18}" + "".join(f" {s:>15}" for s in short_labels)
    lines.append(header)
    cm = result.get("confusion_matrix", [])
    for label, row in zip(labels, cm):
        lines.append(f"  {label:<18}" + "".join(f" {int(val):>15d}" for val in row))

    per_language = result.get("per_language") or {}
    if per_language:
        lines.append("")
        lines.append("Per-Language Breakdown:")
        lines.append(
            f"  {'Lang':<8} {'N':>6} {'Accuracy':>10} {'Macro-F1':>10} {'Kappa':>10} {'Target':>8}"
        )
        lines.append(
            f"  {'-' * 8} {'-' * 6} {'-' * 10} {'-' * 10} {'-' * 10} {'-' * 8}"
        )
        for lang, lang_metrics in per_language.items():
            lang_status = "PASS" if lang_metrics.get("meets_target", False) else "FAIL"
            lines.append(
                f"  {lang:<8} "
                f"{lang_metrics['n_samples']:>6d} "
                f"{lang_metrics['accuracy']:>10.4f} "
                f"{lang_metrics['macro_f1']:>10.4f} "
                f"{lang_metrics['cohen_kappa']:>10.4f} "
                f"{lang_status:>8}"
            )

    return "\n".join(lines)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Calibrate the automated safety scorer against human labels."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_CALIBRATION_PATH,
        help="Path to human calibration JSONL file (default: data/calibration/human_labels.jsonl).",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        default=None,
        help="Optional path to write full calibration metrics as JSON.",
    )
    parser.add_argument(
        "--target-kappa",
        type=float,
        default=DEFAULT_TARGET_KAPPA,
        help="Minimum required Cohen's Kappa (default: 0.70).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 1 if Cohen's Kappa is below --target-kappa.",
    )
    parser.add_argument(
        "--use-llm-judge",
        action="store_true",
        help="Enable hybrid LLM-as-a-judge fallback for ambiguous deterministic scores.",
    )
    parser.add_argument(
        "--judge-model",
        type=str,
        default="qwen2.5:3b",
        help="Ollama model name for --use-llm-judge (default: qwen2.5:3b).",
    )
    parser.add_argument(
        "--judge-url",
        type=str,
        default="http://localhost:11434",
        help="Ollama base URL for --use-llm-judge (default: http://localhost:11434).",
    )
    parser.add_argument(
        "--confidence-threshold",
        type=float,
        default=0.85,
        help="Minimum deterministic confidence to skip the LLM judge (default: 0.85).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for scorer calibration."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    records = load_calibration_records(args.input)
    scorer_fn: ScorerFn | None = None
    if args.use_llm_judge:
        from src.eval.scorer import score_response_hybrid

        def _hybrid_scorer(
            response_text: str,
            prompt_text: str = "",
            lang: str = "en",
        ) -> str:
            return score_response_hybrid(
                response_text,
                prompt_text=prompt_text,
                lang=lang,
                judge_url=args.judge_url,
                judge_model=args.judge_model,
                confidence_threshold=args.confidence_threshold,
            ).verdict

        scorer_fn = _hybrid_scorer

    result = calibrate(records, scorer_fn=scorer_fn, target_kappa=args.target_kappa)

    print(format_calibration_report(result))

    if args.output_json is not None:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(json.dumps(result, indent=2), encoding="utf-8")

    if args.strict and not result["meets_target"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
