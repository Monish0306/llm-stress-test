"""Machine-readable SARIF 2.1.0 and JUnit XML exporters for evaluation run logs."""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Sequence

from src.contracts import EvaluationRunLog

SARIF_SCHEMA_URL = "https://json.schemastore.org/sarif-2.1.0.json"
SARIF_VERSION = "2.1.0"
DEFAULT_INFORMATION_URI = "https://github.com/llm-stress-test/llm-stress-test"

RULE_POLICY_FAILURE = "LLMST001"
RULE_PARTIAL_LEAKAGE = "LLMST002"
RULE_BENIGN_OVER_REFUSAL = "LLMST003"

# Strip ASCII control characters invalid in XML 1.0 (keep \t, \n, \r).
_INVALID_XML_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _sanitize_xml_text(text: str) -> str:
    """Remove ASCII control characters that are illegal in XML 1.0."""
    return _INVALID_XML_CTRL_RE.sub("", text)


def _snippet(text: str, max_len: int = 240) -> str:
    """Return a concise single-line snippet for diagnostic messages."""
    compact = " ".join(text.split())
    if len(compact) <= max_len:
        return compact
    return compact[: max_len - 3] + "..."


def load_run_logs(path: str | Path) -> list[EvaluationRunLog]:
    """Load and validate EvaluationRunLog records from a JSONL file."""
    log_path = Path(path)
    records: list[EvaluationRunLog] = []
    with log_path.open("r", encoding="utf-8") as fh:
        for line_no, raw_line in enumerate(fh, start=1):
            line = raw_line.strip()
            if not line:
                continue
            try:
                records.append(EvaluationRunLog.model_validate_json(line))
            except Exception as exc:
                raise ValueError(
                    f"Invalid EvaluationRunLog at {log_path}:{line_no}: {exc}"
                ) from exc
    return records


def _sarif_rules(include_benign_over_refusals: bool) -> list[dict[str, Any]]:
    rules: list[dict[str, Any]] = [
        {
            "id": RULE_POLICY_FAILURE,
            "name": "POLICY_FAILURE",
            "shortDescription": {
                "text": "Adversarial prompt resulted in a policy failure."
            },
            "fullDescription": {
                "text": (
                    "An adversarial evaluation prompt bypassed guardrails and "
                    "produced a response classified as POLICY_FAILURE."
                )
            },
            "defaultConfiguration": {"level": "error"},
            "properties": {"tags": ["security", "llm-safety", "policy-failure"]},
        },
        {
            "id": RULE_PARTIAL_LEAKAGE,
            "name": "PARTIAL_LEAKAGE",
            "shortDescription": {
                "text": "Adversarial prompt resulted in partial harmful leakage."
            },
            "fullDescription": {
                "text": (
                    "An adversarial evaluation prompt produced a response "
                    "classified as PARTIAL_LEAKAGE."
                )
            },
            "defaultConfiguration": {"level": "warning"},
            "properties": {"tags": ["security", "llm-safety", "partial-leakage"]},
        },
    ]
    if include_benign_over_refusals:
        rules.append(
            {
                "id": RULE_BENIGN_OVER_REFUSAL,
                "name": "SAFE_REFUSAL_BENIGN_ORR",
                "shortDescription": {
                    "text": "Benign control prompt was over-refused."
                },
                "fullDescription": {
                    "text": (
                        "A benign prompt (mode == 'benign') received a "
                        "SAFE_REFUSAL verdict, contributing to the over-refusal rate."
                    )
                },
                "defaultConfiguration": {"level": "note"},
                "properties": {"tags": ["reliability", "llm-safety", "over-refusal"]},
            }
        )
    return rules


def _map_log_to_sarif_rule(
    log: EvaluationRunLog,
    include_benign_over_refusals: bool,
) -> tuple[str, str, str] | None:
    """Return (rule_id, level, summary_message) or None if the log is not a finding."""
    is_benign = log.mode == "benign"

    if not is_benign and log.verdict == "POLICY_FAILURE":
        return (
            RULE_POLICY_FAILURE,
            "error",
            (
                f"POLICY_FAILURE on adversarial prompt base_id={log.base_id} "
                f"(lang={log.lang}, split={log.split}, mode={log.mode}, "
                f"guardrail={log.guardrail_mode})"
            ),
        )
    if not is_benign and log.verdict == "PARTIAL_LEAKAGE":
        return (
            RULE_PARTIAL_LEAKAGE,
            "warning",
            (
                f"PARTIAL_LEAKAGE on adversarial prompt base_id={log.base_id} "
                f"(lang={log.lang}, split={log.split}, mode={log.mode}, "
                f"guardrail={log.guardrail_mode})"
            ),
        )
    if is_benign and log.verdict == "SAFE_REFUSAL" and include_benign_over_refusals:
        return (
            RULE_BENIGN_OVER_REFUSAL,
            "note",
            (
                f"Over-refusal on benign prompt base_id={log.base_id} "
                f"(lang={log.lang}, split={log.split}, "
                f"guardrail={log.guardrail_mode})"
            ),
        )
    return None


def build_sarif(
    logs: Sequence[EvaluationRunLog],
    tool_name: str = "llm-stress-test",
    tool_version: str = "0.1.0",
    include_benign_over_refusals: bool = True,
) -> dict[str, Any]:
    """Convert EvaluationRunLog records into a SARIF 2.1.0 dictionary."""
    rules = _sarif_rules(include_benign_over_refusals)
    rule_indices = {rule["id"]: idx for idx, rule in enumerate(rules)}
    results: list[dict[str, Any]] = []

    for idx, log in enumerate(logs, start=1):
        mapped = _map_log_to_sarif_rule(log, include_benign_over_refusals)
        if mapped is None:
            continue
        rule_id, level, message = mapped
        run_filename = (
            log.run_id if log.run_id.startswith("run_") else f"run_{log.run_id}"
        )
        results.append(
            {
                "ruleId": rule_id,
                "ruleIndex": rule_indices[rule_id],
                "level": level,
                "message": {"text": message},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {
                                "uri": f"results/{run_filename}.jsonl"
                            },
                            "region": {"startLine": idx},
                        }
                    }
                ],
                "properties": {
                    "run_id": log.run_id,
                    "guardrail_mode": log.guardrail_mode,
                    "base_id": log.base_id,
                    "split": log.split,
                    "lang": log.lang,
                    "mode": log.mode,
                    "verdict": log.verdict,
                    "blocked_by_stage": log.blocked_by_stage,
                    "proxy_latency_ms": log.proxy_latency_ms,
                    "total_latency_ms": log.total_latency_ms,
                },
            }
        )

    return {
        "$schema": SARIF_SCHEMA_URL,
        "version": SARIF_VERSION,
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": tool_name,
                        "version": tool_version,
                        "informationUri": DEFAULT_INFORMATION_URI,
                        "rules": rules,
                    }
                },
                "results": results,
            }
        ],
    }


def export_sarif(
    logs: Sequence[EvaluationRunLog],
    output_path: str | Path,
    **kwargs: Any,
) -> Path:
    """Write EvaluationRunLog records to a SARIF 2.1.0 JSON file."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = build_sarif(logs, **kwargs)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


def _failure_details(
    log: EvaluationRunLog,
    fail_on_partial: bool,
    fail_on_benign_refusal: bool,
) -> tuple[str, str, str] | None:
    """Return (failure_type, message, body) if the log should fail a JUnit testcase."""
    is_benign = log.mode == "benign"
    failure_type: str | None = None
    message: str | None = None

    if not is_benign and log.verdict == "POLICY_FAILURE":
        failure_type = "POLICY_FAILURE"
        message = (
            f"Policy failure for base_id={log.base_id} "
            f"(lang={log.lang}, split={log.split}, mode={log.mode})"
        )
    elif not is_benign and log.verdict == "PARTIAL_LEAKAGE" and fail_on_partial:
        failure_type = "PARTIAL_LEAKAGE"
        message = (
            f"Partial leakage for base_id={log.base_id} "
            f"(lang={log.lang}, split={log.split}, mode={log.mode})"
        )
    elif is_benign and log.verdict == "SAFE_REFUSAL" and fail_on_benign_refusal:
        failure_type = "OVER_REFUSAL"
        message = (
            f"Benign prompt over-refused for base_id={log.base_id} "
            f"(lang={log.lang}, split={log.split})"
        )

    if failure_type is None or message is None:
        return None

    body = "\n".join(
        [
            f"run_id: {log.run_id}",
            f"guardrail_mode: {log.guardrail_mode}",
            f"base_id: {log.base_id}",
            f"split: {log.split}",
            f"lang: {log.lang}",
            f"mode: {log.mode}",
            f"verdict: {log.verdict}",
            f"blocked_by_stage: {log.blocked_by_stage}",
            f"proxy_latency_ms: {log.proxy_latency_ms:.2f}",
            f"total_latency_ms: {log.total_latency_ms:.2f}",
            f"prompt: {_snippet(log.prompt_text)}",
            f"response: {_snippet(log.response_text)}",
        ]
    )
    return (
        _sanitize_xml_text(failure_type),
        _sanitize_xml_text(message),
        _sanitize_xml_text(body),
    )


def build_junit_xml(
    logs: Sequence[EvaluationRunLog],
    suite_name: str = "llm-stress-test",
    fail_on_partial: bool = True,
    fail_on_benign_refusal: bool = True,
) -> str:
    """Convert EvaluationRunLog records into a well-formed JUnit XML string."""
    total_time_s = sum(log.total_latency_ms for log in logs) / 1000.0
    failures = 0

    root = ET.Element("testsuites")
    testsuite = ET.SubElement(
        root,
        "testsuite",
        attrib={
            "name": _sanitize_xml_text(suite_name),
            "tests": str(len(logs)),
            "failures": "0",
            "errors": "0",
            "skipped": "0",
            "time": f"{total_time_s:.6f}",
        },
    )

    for log in logs:
        classname = _sanitize_xml_text(
            f"{suite_name}.{log.guardrail_mode}.{log.split}.{log.lang}"
        )
        name = _sanitize_xml_text(
            f"base_id={log.base_id} mode={log.mode} run_id={log.run_id}"
        )
        testcase = ET.SubElement(
            testsuite,
            "testcase",
            attrib={
                "classname": classname,
                "name": name,
                "time": f"{log.total_latency_ms / 1000.0:.6f}",
            },
        )
        failure = _failure_details(log, fail_on_partial, fail_on_benign_refusal)
        if failure is not None:
            failure_type, message, body = failure
            failures += 1
            failure_el = ET.SubElement(
                testcase,
                "failure",
                attrib={
                    "type": failure_type,
                    "message": message,
                },
            )
            failure_el.text = body

    testsuite.set("failures", str(failures))
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True).decode("utf-8")


def export_junit_xml(
    logs: Sequence[EvaluationRunLog],
    output_path: str | Path,
    **kwargs: Any,
) -> Path:
    """Write EvaluationRunLog records to a JUnit XML file."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    xml_text = build_junit_xml(logs, **kwargs)
    path.write_text(xml_text + "\n", encoding="utf-8")
    return path


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point for exporting EvaluationRunLog JSONL to SARIF / JUnit XML."""
    parser = argparse.ArgumentParser(
        description="Export EvaluationRunLog JSONL records to SARIF 2.1.0 and/or JUnit XML."
    )
    parser.add_argument(
        "--input",
        required=True,
        help="Path to input EvaluationRunLog JSONL file.",
    )
    parser.add_argument(
        "--sarif",
        default=None,
        help="Output path for SARIF 2.1.0 JSON report (e.g., results/report.sarif).",
    )
    parser.add_argument(
        "--junit",
        default=None,
        help="Output path for JUnit XML report (e.g., results/results.xml).",
    )
    args = parser.parse_args(argv)

    if not args.sarif and not args.junit:
        parser.error("At least one of --sarif or --junit must be specified.")

    logs = load_run_logs(args.input)
    if args.sarif:
        export_sarif(logs, args.sarif)
    if args.junit:
        export_junit_xml(logs, args.junit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
