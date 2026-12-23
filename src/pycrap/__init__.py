"""CRAP (Change Risk Anti-Patterns) analysis tool for Python."""

from .analyzer import analyze_paths
from .complexity import analyze_file_complexity, analyze_source_complexity
from .coverage import load_coverage
from .models import (
    AnalysisReport,
    AnalysisSummary,
    FileCoverage,
    FunctionMetrics,
    FunctionReport,
)
from .scoring import (
    classify_risk,
    compute_crap,
    coverage_needed_for_threshold,
    recommend_action,
)

__all__ = [
    "AnalysisReport",
    "AnalysisSummary",
    "FileCoverage",
    "FunctionMetrics",
    "FunctionReport",
    "analyze_file_complexity",
    "analyze_paths",
    "analyze_source_complexity",
    "classify_risk",
    "compute_crap",
    "coverage_needed_for_threshold",
    "load_coverage",
    "recommend_action",
]

__version__ = "0.1.0"
