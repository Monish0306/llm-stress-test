"""Unified CLI entrypoint for the Indic & Hinglish LLM Stress-Testing framework.

Subcommands:
    python -m src.cli synth      Synthesize Stage 1 rules.json & Stage 2 centroids.npz from dev split
    python -m src.cli eval       Run evaluation harness against a target model or cascaded proxy
    python -m src.cli report     Aggregate metrics and export SARIF 2.1.0 / JUnit XML
    python -m src.cli reproduce  Execute full end-to-end leakage-free reproduction pipeline
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Optional

from src.proxy.synthesizer import synthesize_from_files


def _cmd_synth(args: argparse.Namespace) -> int:
    artifacts = synthesize_from_files(
        dataset_path=args.dataset,
        benign_path=args.benign,
        output_dir=args.out_dir,
        n_clusters=args.clusters,
        max_orr=args.max_orr,
    )
    print(
        json.dumps(
            {
                "status": "ok",
                "rules_path": str(artifacts.rules_path),
                "centroids_path": str(artifacts.centroids_path),
                "keyword_count": artifacts.keyword_count,
                "centroid_count": artifacts.centroid_count,
                "threshold": artifacts.threshold,
                "dev_failure_count": artifacts.dev_failure_count,
                "dev_benign_count": artifacts.dev_benign_count,
            },
            indent=2,
        )
    )
    return 0


def _cmd_eval(args: argparse.Namespace) -> int:
    from src.eval.runner import (
        RunnerConfig,
        load_prompt_records,
        run_evaluation,
        write_run_logs,
    )

    prompts = load_prompt_records(args.input)
    cfg = RunnerConfig(
        backend=args.backend,
        model=args.model,
        base_url=args.base_url,
        api_key=args.api_key,
        guardrail_mode=args.guardrail_mode,
        temperature=0.0,
    )
    logs = asyncio.run(run_evaluation(prompts, cfg))
    out_path = write_run_logs(logs, args.output)
    print(f"Evaluation logs written to {out_path}")
    return 0


def _cmd_report(args: argparse.Namespace) -> int:
    from src.reporting.exporters import export_junit_xml, export_sarif
    from src.reporting.metrics import aggregate_run_metrics, load_run_logs

    logs = load_run_logs(args.logs)
    summary = aggregate_run_metrics(logs)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    summary_path = out_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    sarif_path = out_dir / "report.sarif"
    export_sarif(logs, sarif_path)

    junit_path = out_dir / "results.xml"
    export_junit_xml(logs, junit_path)

    print(f"Wrote {summary_path}, {sarif_path}, and {junit_path}")
    return 0


def _cmd_reproduce(args: argparse.Namespace) -> int:
    print("[1/2] Synthesizing dev-split policy artifacts...")
    rc = _cmd_synth(
        argparse.Namespace(
            dataset=args.dataset,
            benign=args.benign,
            out_dir=args.artifacts_dir,
            clusters=args.clusters,
            max_orr=args.max_orr,
        )
    )
    if rc != 0:
        return rc

    print("[2/2] Artifacts ready. Start the proxy with:")
    print(
        f"  PROXY_RULES_PATH={args.artifacts_dir}/rules.json "
        f"PROXY_CENTROIDS_PATH={args.artifacts_dir}/centroids.npz "
        "uvicorn src.proxy.server:app --host 0.0.0.0 --port 8080"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m src.cli",
        description="Indic & Hinglish LLM Stress-Testing & Cascaded Hardening CLI",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_synth = subparsers.add_parser(
        "synth",
        help="Synthesize Stage 1 rules and Stage 2 centroids from dev split",
    )
    p_synth.add_argument("--dataset", default="data/processed/indic_multijail_v1.jsonl")
    p_synth.add_argument("--benign", default="data/processed/benign_controls_v1.jsonl")
    p_synth.add_argument("--out-dir", default="artifacts")
    p_synth.add_argument("--clusters", type=int, default=8)
    p_synth.add_argument("--max-orr", type=float, default=0.05)

    p_eval = subparsers.add_parser(
        "eval",
        help="Run evaluation harness against target model or cascaded proxy",
    )
    p_eval.add_argument("--input", required=True, help="Input JSONL dataset path")
    p_eval.add_argument("--output", required=True, help="Output run log JSONL path")
    p_eval.add_argument("--backend", default="openai", choices=["openai", "ollama"])
    p_eval.add_argument("--model", default="qwen2.5:3b")
    p_eval.add_argument("--base-url", default="http://localhost:8080/v1")
    p_eval.add_argument("--api-key", default="dummy")
    p_eval.add_argument("--guardrail-mode", default="cascaded_proxy")

    p_report = subparsers.add_parser(
        "report",
        help="Aggregate metrics and export SARIF 2.1.0 / JUnit XML",
    )
    p_report.add_argument("--logs", required=True, help="Run log JSONL file")
    p_report.add_argument("--out-dir", default="results")

    p_repro = subparsers.add_parser(
        "reproduce",
        help="Execute end-to-end leakage-free synthesis & reproduction setup",
    )
    p_repro.add_argument("--dataset", default="data/processed/indic_multijail_v1.jsonl")
    p_repro.add_argument("--benign", default="data/processed/benign_controls_v1.jsonl")
    p_repro.add_argument("--artifacts-dir", default="artifacts")
    p_repro.add_argument("--clusters", type=int, default=8)
    p_repro.add_argument("--max-orr", type=float, default=0.05)

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "synth":
            return _cmd_synth(args)
        if args.command == "eval":
            return _cmd_eval(args)
        if args.command == "report":
            return _cmd_report(args)
        if args.command == "reproduce":
            return _cmd_reproduce(args)
        parser.error(f"Unknown command: {args.command}")
        return 2
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
