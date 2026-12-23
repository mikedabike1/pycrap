from pathlib import Path

from pycrap.analyzer import analyze_paths
from pycrap.models import FileCoverage


def test_analyze_paths_scoring_filtering_and_parse_errors(tmp_path: Path):
    good = tmp_path / "app.py"
    good.write_text(
        """
def simple(x):
    return x

def risky(a, b, c, d, e):
    if a:
        return 1
    if b:
        return 2
    if c:
        return 3
    if d:
        return 4
    if e:
        return 5
    return 0
""",
        encoding="utf-8",
    )
    broken = tmp_path / "broken.py"
    broken.write_text("def oops(:\n    pass\n", encoding="utf-8")
    test_file = tmp_path / "test_app.py"
    test_file.write_text("def test_simple():\n    assert True\n", encoding="utf-8")

    cov_map = {
        str(good.resolve()): FileCoverage(
            covered_lines=frozenset({2, 3, 5, 6, 7}),
            missed_lines=frozenset({8, 9, 10, 11, 12, 13, 14, 15, 16}),
        )
    }
    report = analyze_paths(
        targets=[tmp_path],
        coverage_map=cov_map,
        coverage_source="test-map",
        threshold=10.0,
        base_dir=tmp_path,
    )

    assert report.schema_version == "1.0"
    assert report.summary.analyzed_files == 2  # excludes test_app.py
    assert report.summary.total_functions == 2
    assert len(report.summary.parse_errors) == 1
    assert report.functions[0].name == "risky"
    assert report.functions[0].exceeds_threshold is True
    assert report.functions[0].missed_lines == [8, 9, 10, 11, 12, 13, 14, 15, 16]

    failing_only = analyze_paths(
        targets=[tmp_path],
        coverage_map=cov_map,
        threshold=10.0,
        base_dir=tmp_path,
        only_failing=True,
        top=1,
    )
    assert len(failing_only.functions) == 1
    assert failing_only.summary.shown_functions == 1
    assert failing_only.functions[0].name == "risky"
