import json
from pathlib import Path

import pytest

from pycrap.coverage import function_line_coverage, load_coverage


def test_load_coverage_json(tmp_path: Path):
    src = tmp_path / "mod.py"
    src.write_text("def f():\n    return 1\n", encoding="utf-8")
    cov_file = tmp_path / "coverage.json"
    cov_file.write_text(
        json.dumps(
            {
                "files": {
                    str(src): {
                        "executed_lines": [1, 2],
                        "missing_lines": [5, 6],
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    loaded = load_coverage(cov_file)
    file_cov = loaded[str(src.resolve())]
    frac, covered, missed = function_line_coverage(file_cov, 1, 6)
    assert frac == pytest.approx(0.5)
    assert covered == [1, 2]
    assert missed == [5, 6]


def test_load_cobertura_xml(tmp_path: Path):
    src = tmp_path / "pkg" / "mod.py"
    src.parent.mkdir()
    src.write_text("def f():\n    pass\n", encoding="utf-8")
    xml_file = tmp_path / "coverage.xml"
    xml_file.write_text(
        f"""<?xml version="1.0" ?>
<coverage version="7.0">
  <sources><source>{tmp_path}</source></sources>
  <packages>
    <package name="pkg">
      <classes>
        <class name="mod.py" filename="pkg/mod.py">
          <lines>
            <line number="1" hits="1"/>
            <line number="2" hits="1"/>
            <line number="3" hits="0"/>
          </lines>
        </class>
      </classes>
    </package>
  </packages>
</coverage>
""",
        encoding="utf-8",
    )
    loaded = load_coverage(xml_file)
    file_cov = loaded[str(src.resolve())]
    frac, covered, missed = function_line_coverage(file_cov, 1, 3)
    assert frac == pytest.approx(2 / 3)
    assert covered == [1, 2]
    assert missed == [3]


def test_load_coverage_errors(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        load_coverage(tmp_path / "missing.json")
    bad = tmp_path / "bad.txt"
    bad.write_text("not coverage data", encoding="utf-8")
    with pytest.raises(ValueError):
        load_coverage(bad)
