"""Coverage data loading (coverage.py JSON, Cobertura XML) and runner helpers."""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from .models import FileCoverage


def _normalize_path(raw_path: str, base_dir: Path | None = None) -> str:
    """Normalize a source file path to a resolved POSIX string for reliable matching."""
    candidate = Path(raw_path)
    if not candidate.is_absolute() and base_dir is not None:
        candidate = base_dir / candidate
    try:
        return str(candidate.resolve())
    except OSError:
        return os.path.normpath(str(candidate))


def _load_coverage_json(path: Path) -> dict[str, FileCoverage]:
    """Load coverage.py JSON format into a mapping of resolved file path -> FileCoverage."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    files = payload.get("files", {})
    if not isinstance(files, dict):
        raise ValueError(f"Invalid coverage JSON in {path}: expected 'files' object")

    result: dict[str, FileCoverage] = {}
    base_dir = path.parent
    for raw_name, entry in files.items():
        if not isinstance(entry, dict):
            continue
        executed = frozenset(int(line) for line in entry.get("executed_lines", ()))
        missing = frozenset(int(line) for line in entry.get("missing_lines", ()))
        resolved = _normalize_path(raw_name, base_dir=base_dir)
        result[resolved] = FileCoverage(covered_lines=executed, missed_lines=missing)
    return result


def _parse_cobertura_class(cls_elem: ET.Element, sources: list[Path], base_dir: Path) -> tuple[str, FileCoverage] | None:
    """Parse a single Cobertura <class> element."""
    filename = cls_elem.attrib.get("filename")
    if not filename:
        return None

    covered: set[int] = set()
    missed: set[int] = set()
    for line_elem in cls_elem.findall("./lines/line"):
        num_str = line_elem.attrib.get("number")
        hits_str = line_elem.attrib.get("hits", "0")
        if num_str is None:
            continue
        line_num = int(num_str)
        if int(hits_str) > 0:
            covered.add(line_num)
        else:
            missed.add(line_num)

    resolved = _resolve_cobertura_filename(filename, sources, base_dir)
    return resolved, FileCoverage(covered_lines=frozenset(covered), missed_lines=frozenset(missed))


def _resolve_cobertura_filename(filename: str, sources: list[Path], base_dir: Path) -> str:
    """Resolve a Cobertura filename against declared <sources> entries."""
    raw = Path(filename)
    if raw.is_absolute():
        return _normalize_path(filename)
    for src in sources:
        candidate = src / raw
        if candidate.exists():
            return _normalize_path(str(candidate))
    return _normalize_path(filename, base_dir=base_dir)


def _merge_coverage(existing: FileCoverage | None, incoming: FileCoverage) -> FileCoverage:
    """Merge two FileCoverage records for the same source file."""
    if existing is None:
        return incoming
    covered = existing.covered_lines | incoming.covered_lines
    missed = (existing.missed_lines | incoming.missed_lines) - covered
    return FileCoverage(covered_lines=covered, missed_lines=missed)


def _load_cobertura_xml(path: Path) -> dict[str, FileCoverage]:
    """Load Cobertura XML format (e.g. `coverage xml` or `pytest --cov-report=xml`)."""
    tree = ET.parse(path)
    root = tree.getroot()
    base_dir = path.parent
    sources = [
        Path(elem.text.strip())
        for elem in root.findall("./sources/source")
        if elem.text and elem.text.strip()
    ]

    result: dict[str, FileCoverage] = {}
    for cls_elem in root.findall(".//class"):
        parsed = _parse_cobertura_class(cls_elem, sources, base_dir)
        if parsed is None:
            continue
        resolved, file_cov = parsed
        result[resolved] = _merge_coverage(result.get(resolved), file_cov)
    return result


def load_coverage(path: Path) -> dict[str, FileCoverage]:
    """Load line coverage from either coverage.py JSON or Cobertura XML."""
    if not path.exists():
        raise FileNotFoundError(f"Coverage file not found: {path}")
    suffix = path.suffix.lower()
    if suffix == ".json":
        return _load_coverage_json(path)
    if suffix == ".xml":
        return _load_cobertura_xml(path)
    head = path.read_text(encoding="utf-8", errors="ignore").lstrip()[:1]
    if head == "{":
        return _load_coverage_json(path)
    if head == "<":
        return _load_cobertura_xml(path)
    raise ValueError(f"Unsupported coverage format for {path} (expected .json or .xml)")


def _build_coverage_command(tool: str, args: list[str]) -> list[str]:
    """Build a command invoking coverage.py using the current Python if available, else PATH."""
    import importlib.util
    import shutil

    if importlib.util.find_spec(tool) is not None:
        return [sys.executable, "-m", tool, *args]
    exe = shutil.which(tool)
    if exe:
        return [exe, *args]
    return [sys.executable, "-m", tool, *args]


def _run_coverage_pytest(
    source_paths: list[str] | None,
    extra_args: list[str],
    cwd: Path,
    env: dict[str, str],
) -> subprocess.CompletedProcess[str]:
    """Run pytest under coverage.py inside the active environment."""
    base_args = ["run"]
    if source_paths:
        base_args.extend(["--source", ",".join(source_paths)])

    cmd = _build_coverage_command("coverage", [*base_args, "-m", "pytest", *extra_args])
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)


def run_pytest_coverage(
    cwd: Path,
    pytest_args: str | None = None,
    source_paths: list[str] | None = None,
) -> tuple[dict[str, FileCoverage], str]:
    """Run pytest under coverage.py in a temporary directory and return parsed coverage."""
    extra_args = shlex.split(pytest_args) if pytest_args else []
    with tempfile.TemporaryDirectory(prefix="pycrap_cov_") as tmp:
        data_file = Path(tmp) / ".coverage"
        json_file = Path(tmp) / "coverage.json"
        env = os.environ.copy()
        env["COVERAGE_FILE"] = str(data_file)

        proc = _run_coverage_pytest(source_paths, extra_args, cwd, env)
        if not data_file.exists():
            detail = (proc.stderr or proc.stdout).strip()
            raise RuntimeError(
                f"coverage run failed (exit {proc.returncode}): {detail}. "
                "Ensure 'coverage' and 'pytest' are installed in the same Python environment, "
                "or pass --coverage <coverage.json|coverage.xml>."
            )

        json_cmd = _build_coverage_command("coverage", ["json", "-o", str(json_file)])
        json_proc = subprocess.run(json_cmd, cwd=cwd, env=env, capture_output=True, text=True)
        if json_proc.returncode != 0 or not json_file.exists():
            detail = (json_proc.stderr or json_proc.stdout).strip()
            raise RuntimeError(f"coverage json failed (exit {json_proc.returncode}): {detail}")

        cov_map = _load_coverage_json(json_file)
        if not cov_map and proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip()
            raise RuntimeError(f"pytest failed with no coverage collected (exit {proc.returncode}): {detail}")
        return cov_map, f"pytest (exit {proc.returncode})"


def function_line_coverage(
    file_cov: FileCoverage | None,
    start_line: int,
    end_line: int,
) -> tuple[float | None, list[int], list[int]]:
    """Compute covered fraction and exact covered/missed lines for a line range."""
    if file_cov is None:
        return None, [], []

    covered = sorted(line for line in file_cov.covered_lines if start_line <= line <= end_line)
    missed = sorted(line for line in file_cov.missed_lines if start_line <= line <= end_line)
    total = len(covered) + len(missed)
    if total == 0:
        return None, [], []
    return len(covered) / total, covered, missed
