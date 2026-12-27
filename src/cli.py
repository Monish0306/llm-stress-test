"""Unified CLI entrypoint (wired in Phase 3 by Person 3)."""

from __future__ import annotations

import argparse
import sys


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m src.cli",
        description="Indic & Hinglish LLM Stress-Testing & Cascaded Hardening CLI",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    for cmd, help_text in (
        ("synth", "Synthesize Stage 1 rules and Stage 2 centroids from dev split"),
        ("eval", "Run evaluation harness against target model or cascaded proxy"),
        ("report", "Aggregate metrics and export SARIF 2.1.0 / JUnit XML"),
        ("reproduce", "Execute full end-to-end leakage-free reproduction pipeline"),
    ):
        subparsers.add_parser(cmd, help=help_text)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    print(f"Command '{args.command}' is stubbed for Phase 3 integration.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
