"""CRAP score calculation, risk classification, and agent recommendations."""

from __future__ import annotations

DEFAULT_CRAP_THRESHOLD = 30.0


def compute_crap(complexity: int, coverage: float) -> float:
    """Compute the Change Risk Anti-Patterns (CRAP) score.

    Formula (Savoia & Evans, 2007):
        CRAP(m) = comp(m)^2 * (1 - cov(m))^3 + comp(m)
    """
    comp = max(1, int(complexity))
    cov = max(0.0, min(1.0, float(coverage)))
    return round((comp**2) * ((1.0 - cov) ** 3) + comp, 2)


def classify_risk(crap: float) -> str:
    """Map a numeric CRAP score to a qualitative risk band."""
    if crap < 10.0:
        return "low"
    if crap < 30.0:
        return "moderate"
    if crap < 60.0:
        return "high"
    return "critical"


def coverage_needed_for_threshold(complexity: int, threshold: float = DEFAULT_CRAP_THRESHOLD) -> float | None:
    """Return the minimum coverage fraction (0.0-1.0) needed so CRAP <= threshold.

    Returns ``None`` if even 100% coverage cannot meet the threshold (i.e. complexity > threshold).
    Returns ``0.0`` if 0% coverage already meets the threshold.
    """
    comp = max(1, int(complexity))
    if comp > threshold:
        return None
    if compute_crap(comp, 0.0) <= threshold:
        return 0.0
    rhs = (threshold - comp) / (comp**2)
    needed = 1.0 - (rhs ** (1.0 / 3.0))
    return round(max(0.0, min(1.0, needed)), 4)


def recommend_action(
    complexity: int,
    coverage: float | None,
    crap: float,
    threshold: float = DEFAULT_CRAP_THRESHOLD,
) -> str:
    """Return a concise, deterministic action label for a coding agent."""
    if crap <= threshold:
        return "ok"
    if complexity > threshold:
        return "refactor_required"
    if coverage is None:
        return "measure_coverage_or_refactor"
    needed = coverage_needed_for_threshold(complexity, threshold)
    if needed is not None and needed <= 0.85:
        return "add_tests"
    return "refactor_and_test"
