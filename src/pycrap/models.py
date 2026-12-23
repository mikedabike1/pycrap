"""Data models for pycrap analysis."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class FunctionMetrics:
    """Static AST-derived metrics for a single Python function or method."""

    file: str
    name: str
    qualname: str
    kind: str  # "function" | "async_function" | "method" | "async_method"
    lineno: int
    end_lineno: int
    complexity: int

    @property
    def id(self) -> str:
        return f"{self.file}::{self.qualname}"

    @property
    def loc(self) -> int:
        return max(1, self.end_lineno - self.lineno + 1)


@dataclass(frozen=True)
class FileCoverage:
    """Line-level coverage data for a single source file."""

    covered_lines: frozenset[int]
    missed_lines: frozenset[int]

    @property
    def executable_lines(self) -> frozenset[int]:
        return self.covered_lines | self.missed_lines


@dataclass(frozen=True)
class FunctionReport:
    """Combined complexity, coverage, CRAP score, and agent guidance."""

    id: str
    file: str
    name: str
    qualname: str
    kind: str
    lineno: int
    end_lineno: int
    loc: int
    complexity: int
    coverage: float | None
    coverage_known: bool
    crap: float
    risk: str
    exceeds_threshold: bool
    coverage_needed_for_threshold: float | None
    recommendation: str
    executable_lines: int
    covered_lines: list[int] = field(default_factory=list)
    missed_lines: list[int] = field(default_factory=list)

    def to_dict(self, include_lines: bool = True) -> dict[str, Any]:
        data = asdict(self)
        if not include_lines:
            data.pop("covered_lines", None)
            data.pop("missed_lines", None)
        return data


@dataclass(frozen=True)
class AnalysisSummary:
    """Aggregate CRAP statistics across the analyzed codebase."""

    analyzed_files: int
    total_functions: int
    shown_functions: int
    crap_threshold: float
    failing_count: int
    max_crap: float
    avg_crap: float
    total_crap: float
    crap_load: float
    coverage_source: str | None
    risk_counts: dict[str, int]
    parse_errors: list[dict[str, str]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AnalysisReport:
    """Top-level report returned by the analyzer and serialized for agents."""

    schema_version: str
    summary: AnalysisSummary
    functions: list[FunctionReport]

    def to_dict(self, include_lines: bool = True) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "summary": self.summary.to_dict(),
            "functions": [fn.to_dict(include_lines=include_lines) for fn in self.functions],
        }
