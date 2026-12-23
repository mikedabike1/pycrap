"""Core analyzer orchestrating file discovery, complexity, coverage, and CRAP scoring."""

from __future__ import annotations

import fnmatch
import os
from pathlib import Path

from .complexity import analyze_file_complexity
from .coverage import function_line_coverage
from .models import (
    AnalysisReport,
    AnalysisSummary,
    FileCoverage,
    FunctionMetrics,
    FunctionReport,
)
from .scoring import (
    DEFAULT_CRAP_THRESHOLD,
    classify_risk,
    compute_crap,
    coverage_needed_for_threshold,
    recommend_action,
)

SCHEMA_VERSION = "1.0"

DEFAULT_EXCLUDES = (
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
    "build",
    "dist",
    "*.egg-info",
)


def _is_test_file(path: Path) -> bool:
    name = path.name
    return name.startswith("test_") or name.endswith("_test.py") or name == "conftest.py"


def _is_excluded(path: Path, root: Path, excludes: tuple[str, ...]) -> bool:
    try:
        rel_parts = path.relative_to(root).parts
        rel_posix = path.relative_to(root).as_posix()
    except ValueError:
        rel_parts = path.parts
        rel_posix = path.as_posix()
    for pattern in excludes:
        if any(fnmatch.fnmatch(part, pattern) for part in rel_parts):
            return True
        if fnmatch.fnmatch(rel_posix, pattern):
            return True
    return False


def discover_python_files(
    targets: list[Path],
    excludes: tuple[str, ...] = DEFAULT_EXCLUDES,
    include_tests: bool = False,
) -> list[Path]:
    """Recursively collect Python source files from target files or directories."""
    seen: set[Path] = set()
    files: list[Path] = []
    for target in targets:
        if target.is_file():
            resolved = target.resolve()
            if resolved not in seen:
                seen.add(resolved)
                files.append(resolved)
            continue
        if not target.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(target):
            current = Path(dirpath)
            dirnames[:] = sorted(
                d for d in dirnames if not _is_excluded(current / d, target, excludes)
            )
            for filename in sorted(filenames):
                if not filename.endswith(".py"):
                    continue
                candidate = current / filename
                if _is_excluded(candidate, target, excludes):
                    continue
                if not include_tests and _is_test_file(candidate):
                    continue
                resolved = candidate.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    files.append(resolved)
    return files


def _display_path(path: Path, base_dir: Path) -> str:
    try:
        return path.relative_to(base_dir.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _lookup_file_coverage(
    file_path: Path,
    coverage_map: dict[str, FileCoverage] | None,
) -> FileCoverage | None:
    if not coverage_map:
        return None
    resolved = str(file_path.resolve())
    if resolved in coverage_map:
        return coverage_map[resolved]
    # Suffix fallback for coverage reports generated on another machine/root
    posix = file_path.as_posix()
    for cov_path, cov_data in coverage_map.items():
        cov_posix = Path(cov_path).as_posix()
        if posix.endswith(cov_posix) or cov_posix.endswith(posix):
            return cov_data
    return None


def _build_function_report(
    metric: FunctionMetrics,
    file_cov: FileCoverage | None,
    threshold: float,
    default_coverage: float,
) -> FunctionReport:
    measured_cov, covered, missed = function_line_coverage(
        file_cov, metric.lineno, metric.end_lineno
    )
    coverage_known = measured_cov is not None
    effective_cov = measured_cov if coverage_known else default_coverage
    rounded_cov = round(measured_cov, 4) if coverage_known else None
    crap = compute_crap(metric.complexity, effective_cov)
    risk = classify_risk(crap)
    exceeds = crap > threshold
    needed = coverage_needed_for_threshold(metric.complexity, threshold)
    rec = recommend_action(metric.complexity, rounded_cov, crap, threshold)

    return FunctionReport(
        id=metric.id,
        file=metric.file,
        name=metric.name,
        qualname=metric.qualname,
        kind=metric.kind,
        lineno=metric.lineno,
        end_lineno=metric.end_lineno,
        loc=metric.loc,
        complexity=metric.complexity,
        coverage=rounded_cov,
        coverage_known=coverage_known,
        crap=crap,
        risk=risk,
        exceeds_threshold=exceeds,
        coverage_needed_for_threshold=needed,
        recommendation=rec,
        executable_lines=len(covered) + len(missed),
        covered_lines=covered,
        missed_lines=missed,
    )


def _sort_reports(reports: list[FunctionReport], sort_by: str) -> list[FunctionReport]:
    if sort_by == "complexity":
        return sorted(reports, key=lambda r: (-r.complexity, -r.crap, r.id))
    if sort_by == "coverage":
        return sorted(reports, key=lambda r: (r.coverage if r.coverage is not None else -1.0, -r.crap, r.id))
    if sort_by == "loc":
        return sorted(reports, key=lambda r: (-r.loc, -r.crap, r.id))
    if sort_by == "file":
        return sorted(reports, key=lambda r: (r.file, r.lineno, r.qualname))
    return sorted(reports, key=lambda r: (-r.crap, -r.complexity, r.id))


def _summarize(
    analyzed_files: int,
    all_reports: list[FunctionReport],
    shown_reports: list[FunctionReport],
    threshold: float,
    coverage_source: str | None,
    parse_errors: list[dict[str, str]],
) -> AnalysisSummary:
    risk_counts = {"low": 0, "moderate": 0, "high": 0, "critical": 0}
    for r in all_reports:
        risk_counts[r.risk] = risk_counts.get(r.risk, 0) + 1

    total = len(all_reports)
    total_crap = round(sum(r.crap for r in all_reports), 2)
    max_crap = max((r.crap for r in all_reports), default=0.0)
    avg_crap = round(total_crap / total, 2) if total else 0.0
    crap_load = round(sum(max(0.0, r.crap - threshold) for r in all_reports), 2)
    failing_count = sum(1 for r in all_reports if r.exceeds_threshold)

    return AnalysisSummary(
        analyzed_files=analyzed_files,
        total_functions=total,
        shown_functions=len(shown_reports),
        crap_threshold=threshold,
        failing_count=failing_count,
        max_crap=max_crap,
        avg_crap=avg_crap,
        total_crap=total_crap,
        crap_load=crap_load,
        coverage_source=coverage_source,
        risk_counts=risk_counts,
        parse_errors=parse_errors,
    )


def analyze_paths(
    targets: list[Path],
    coverage_map: dict[str, FileCoverage] | None = None,
    coverage_source: str | None = None,
    threshold: float = DEFAULT_CRAP_THRESHOLD,
    default_coverage: float = 0.0,
    base_dir: Path | None = None,
    excludes: tuple[str, ...] = DEFAULT_EXCLUDES,
    include_tests: bool = False,
    only_failing: bool = False,
    top: int | None = None,
    sort_by: str = "crap",
) -> AnalysisReport:
    """Analyze Python files under `targets` and return a structured AnalysisReport."""
    root = (base_dir or Path.cwd()).resolve()
    files = discover_python_files(targets, excludes=excludes, include_tests=include_tests)

    all_reports: list[FunctionReport] = []
    parse_errors: list[dict[str, str]] = []
    for file_path in files:
        disp = _display_path(file_path, root)
        try:
            metrics = analyze_file_complexity(file_path, display_path=disp)
        except (SyntaxError, UnicodeDecodeError, OSError) as exc:
            parse_errors.append({"file": disp, "error": str(exc)})
            continue
        file_cov = _lookup_file_coverage(file_path, coverage_map)
        for metric in metrics:
            all_reports.append(
                _build_function_report(metric, file_cov, threshold, default_coverage)
            )

    sorted_reports = _sort_reports(all_reports, sort_by=sort_by)
    shown = [r for r in sorted_reports if r.exceeds_threshold] if only_failing else sorted_reports
    if top is not None and top >= 0:
        shown = shown[:top]

    summary = _summarize(
        analyzed_files=len(files),
        all_reports=all_reports,
        shown_reports=shown,
        threshold=threshold,
        coverage_source=coverage_source,
        parse_errors=parse_errors,
    )
    return AnalysisReport(schema_version=SCHEMA_VERSION, summary=summary, functions=shown)
