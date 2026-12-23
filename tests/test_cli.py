import json
from pathlib import Path

from pycrap.cli import main


def _write_sample_project(tmp_path: Path) -> tuple[Path, Path]:
    src = tmp_path / "sample.py"
    src.write_text(
        """
def complex_fn(a, b, c, d, e):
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
    cov = tmp_path / "coverage.json"
    cov.write_text(
        json.dumps(
            {
                "files": {
                    str(src): {
                        "executed_lines": [2, 3, 4],
                        "missing_lines": [5, 6, 7, 8, 9, 10, 11, 12, 13],
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    return src, cov


def test_cli_json_and_fail_on_threshold(tmp_path: Path, capsys):
    src, cov = _write_sample_project(tmp_path)
    code = main(
        [
            str(src),
            "--coverage",
            str(cov),
            "--format",
            "json",
            "--threshold",
            "20",
            "--fail-on-threshold",
            "--no-lines",
        ]
    )
    captured = capsys.readouterr()
    assert code == 1
    payload = json.loads(captured.out)
    assert payload["schema_version"] == "1.0"
    assert payload["summary"]["failing_count"] == 1
    assert "missed_lines" not in payload["functions"][0]
    assert payload["functions"][0]["recommendation"] == "add_tests"


def test_cli_markdown_and_output_file(tmp_path: Path):
    src, cov = _write_sample_project(tmp_path)
    out = tmp_path / "report.md"
    code = main([str(src), "--coverage", str(cov), "--format", "markdown", "-o", str(out)])
    assert code == 0
    content = out.read_text(encoding="utf-8")
    assert "# CRAP Analysis Report" in content
    assert "complex_fn" in content


def test_cli_invalid_args(tmp_path: Path, capsys):
    code = main([str(tmp_path / "does_not_exist.py")])
    assert code == 2
    assert "error" in capsys.readouterr().err
