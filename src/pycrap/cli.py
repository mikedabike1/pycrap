"""Command-line interface for pycrap."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .analyzer import DEFAULT_EXCLUDES, analyze_paths
from .coverage import load_coverage, run_pytest_coverage
from .formatters import format_report
from .scoring import DEFAULT_CRAP_THRESHOLD


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="pycrap",
        description=(
            "Compute CRAP (Change Risk Anti-Patterns) scores for Python functions "
            "using AST cyclomatic complexity and optional line coverage."
        ),
    )
    parser.add_argument(
        "paths",
        nargs="*",
        default=["."],
        help="Python files or directories to analyze (default: current directory).",
    )
    parser.add_argument(
        "--coverage",
        type=Path,
        default=None,
        help="Path to coverage.py JSON (.json) or Cobertura XML (.xml) report.",
    )
    parser.add_argument(
        "--run-pytest",
        action="store_true",
        help="Automatically run `coverage run -m pytest` to collect fresh line coverage.",
    )
    parser.add_argument(
        "--pytest-args",
        default=None,
        help="Extra arguments passed to pytest when using --run-pytest (quoted string).",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=DEFAULT_CRAP_THRESHOLD,
        help=f"CRAP score threshold for failing functions (default: {DEFAULT_CRAP_THRESHOLD:g}).",
    )
    parser.add_argument(
        "--default-coverage",
        type=float,
        default=0.0,
        help="Assumed coverage fraction (0.0-1.0) when coverage is unavailable (default: 0.0).",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json", "markdown"),
        default="text",
        help="Output format (default: text). Use json for coding agents.",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Emit minified JSON when using --format json.",
    )
    parser.add_argument(
        "--no-lines",
        action="store_true",
        help="Omit covered_lines/missed_lines arrays from JSON output to save tokens.",
    )
    parser.add_argument(
        "--only-failing",
        action="store_true",
        help="Only show functions whose CRAP score exceeds --threshold.",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=None,
        help="Show only the top N functions after sorting.",
    )
    parser.add_argument(
        "--sort",
        choices=("crap", "complexity", "coverage", "loc", "file"),
        default="crap",
        help="Sort order for reported functions (default: crap).",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        help="Additional glob pattern to exclude (repeatable).",
    )
    parser.add_argument(
        "--include-tests",
        action="store_true",
        help="Include test_*.py, *_test.py, and conftest.py files when scanning directories.",
    )
    parser.add_argument(
        "--fail-on-threshold",
        action="store_true",
        help="Exit with code 1 if any analyzed function exceeds --threshold.",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Write the formatted report to a file instead of stdout.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def _resolve_coverage(args: argparse.Namespace, targets: list[Path]):
    """Load coverage from file or run pytest under coverage.py if requested."""
    if args.coverage and args.run_pytest:
        raise ValueError("Cannot specify both --coverage and --run-pytest.")
    if args.coverage is not None:
        return load_coverage(args.coverage), str(args.coverage)
    if args.run_pytest:
        source_paths = [str(p) for p in targets]
        return run_pytest_coverage(
            cwd=Path.cwd(),
            pytest_args=args.pytest_args,
            source_paths=source_paths,
        )
    return None, None


def _validate_args(args: argparse.Namespace) -> None:
    if not (0.0 <= args.default_coverage <= 1.0):
        raise ValueError("--default-coverage must be between 0.0 and 1.0.")
    if args.threshold < 0.0:
        raise ValueError("--threshold must be non-negative.")
    if args.top is not None and args.top < 0:
        raise ValueError("--top must be non-negative.")


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point returning POSIX exit code (0 ok, 1 threshold exceeded, 2 error)."""
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        _validate_args(args)
        targets = [Path(p) for p in args.paths]
        missing = [str(p) for p in targets if not p.exists()]
        if missing:
            raise FileNotFoundError(f"Path(s) not found: {', '.join(missing)}")
        coverage_map, coverage_source = _resolve_coverage(args, targets)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"pycrap: error: {exc}", file=sys.stderr)
        return 2

    excludes = tuple(dict.fromkeys((*DEFAULT_EXCLUDES, *args.exclude)))
    report = analyze_paths(
        targets=targets,
        coverage_map=coverage_map,
        coverage_source=coverage_source,
        threshold=args.threshold,
        default_coverage=args.default_coverage,
        excludes=excludes,
        include_tests=args.include_tests,
        only_failing=args.only_failing,
        top=args.top,
        sort_by=args.sort,
    )

    rendered = format_report(
        report,
        fmt=args.format,
        compact_json=args.compact,
        include_lines=not args.no_lines,
    )
    if args.output is not None:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)

    if args.fail_on_threshold and report.summary.failing_count > 0:
        return 1
    return 0
