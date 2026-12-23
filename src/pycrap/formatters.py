"""Output formatters tailored for both coding agents (JSON/Markdown) and humans (text)."""

from __future__ import annotations

import json

from .models import AnalysisReport, FunctionReport


def _fmt_cov(fn: FunctionReport) -> str:
    if fn.coverage is None:
        return "n/a"
    return f"{fn.coverage * 100:5.1f}%"


def _fmt_cov_compact(fn: FunctionReport) -> str:
    if fn.coverage is None:
        return "n/a"
    return f"{fn.coverage * 100:.1f}%"


def _fmt_needed(fn: FunctionReport) -> str:
    if not fn.exceeds_threshold:
        return "-"
    if fn.coverage_needed_for_threshold is None:
        return "refactor"
    return f"{fn.coverage_needed_for_threshold * 100:.1f}%"


def format_json(report: AnalysisReport, pretty: bool = True, include_lines: bool = True) -> str:
    """Serialize an AnalysisReport as deterministic JSON for coding agents."""
    payload = report.to_dict(include_lines=include_lines)
    if pretty:
        return json.dumps(payload, indent=2) + "\n"
    return json.dumps(payload, separators=(",", ":")) + "\n"


def format_markdown(report: AnalysisReport) -> str:
    """Render an AnalysisReport as concise Markdown suitable for PRs or agent context."""
    s = report.summary
    lines = [
        "# CRAP Analysis Report",
        "",
        (
            f"- Files analyzed: **{s.analyzed_files}** | "
            f"Functions: **{s.total_functions}** | "
            f"Failing (>{s.crap_threshold:g}): **{s.failing_count}**"
        ),
        (
            f"- Max CRAP: **{s.max_crap:.2f}** | "
            f"Avg CRAP: **{s.avg_crap:.2f}** | "
            f"CRAP Load: **{s.crap_load:.2f}**"
        ),
        (
            f"- Risk bands: low={s.risk_counts.get('low', 0)}, "
            f"moderate={s.risk_counts.get('moderate', 0)}, "
            f"high={s.risk_counts.get('high', 0)}, "
            f"critical={s.risk_counts.get('critical', 0)}"
        ),
    ]
    if s.coverage_source:
        lines.append(f"- Coverage source: `{s.coverage_source}`")
    else:
        lines.append("- Coverage source: *none (worst-case 0% assumed unless specified)*")

    lines.extend([
        "",
        "| CRAP | Risk | CC | Cov | Needed | Action | Function |",
        "| ---: | :--- | -: | --: | -----: | :----- | :------- |",
    ])
    for fn in report.functions:
        lines.append(
            f"| {fn.crap:.2f} | {fn.risk} | {fn.complexity} | {_fmt_cov_compact(fn)} "
            f"| {_fmt_needed(fn)} | `{fn.recommendation}` | `{fn.id}` (L{fn.lineno}-{fn.end_lineno}) |"
        )
    if s.parse_errors:
        lines.extend(["", "## Parse Errors"])
        for err in s.parse_errors:
            lines.append(f"- `{err['file']}`: {err['error']}")
    return "\n".join(lines) + "\n"


def format_text(report: AnalysisReport) -> str:
    """Render a compact, readable text table."""
    s = report.summary
    header = (
        f"CRAP analysis: {s.analyzed_files} file(s), {s.total_functions} function(s), "
        f"{s.failing_count} failing (>{s.crap_threshold:g}), "
        f"max={s.max_crap:.2f}, avg={s.avg_crap:.2f}, load={s.crap_load:.2f}"
    )
    lines = [header]
    if not report.functions:
        lines.append("No functions to display.")
    else:
        lines.append(
            f"{'CRAP':>7}  {'RISK':<8}  {'CC':>3}  {'COV':>6}  {'ACTION':<28}  FUNCTION"
        )
        lines.append("-" * 92)
        for fn in report.functions:
            lines.append(
                f"{fn.crap:7.2f}  {fn.risk:<8}  {fn.complexity:3d}  {_fmt_cov(fn):>6}  "
                f"{fn.recommendation:<28}  {fn.id}:{fn.lineno}"
            )
    if s.parse_errors:
        lines.append("")
        lines.append(f"Parse errors ({len(s.parse_errors)}):")
        for err in s.parse_errors:
            lines.append(f"  - {err['file']}: {err['error']}")
    return "\n".join(lines) + "\n"


def format_report(
    report: AnalysisReport,
    fmt: str = "text",
    compact_json: bool = False,
    include_lines: bool = True,
) -> str:
    """Dispatch report rendering to the requested output format."""
    if fmt == "json":
        return format_json(report, pretty=not compact_json, include_lines=include_lines)
    if fmt == "markdown":
        return format_markdown(report)
    return format_text(report)
