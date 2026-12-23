# pycrap

Zero-dependency **CRAP (Change Risk Anti-Patterns)** analysis tool for Python, designed to be run directly by coding agents (and humans).

## Formula

$$\text{CRAP}(m) = \text{comp}(m)^2 \cdot (1 - \text{cov}(m))^3 + \text{comp}(m)$$

- `comp(m)`: McCabe cyclomatic complexity computed from Python's AST (minimum `1`, nested `def`/`class`/`lambda` scopes excluded from outer score).
- `cov(m)`: Line coverage fraction `0.0–1.0` from `coverage.py` JSON or Cobertura XML. When coverage is unavailable, `default_coverage` (default `0.0`) is assumed and `coverage_known` is reported as `false`.

## Risk Bands

| CRAP Score | Risk |
| :--- | :--- |
| `< 10` | `low` |
| `10 – 29.99` | `moderate` |
| `30 – 59.99` | `high` |
| `>= 60` | `critical` |

## Installation

```bash
pip install -e .
# Optional: include coverage + pytest in the same environment for --run-pytest
pip install -e ".[dev]"
```

No third-party runtime dependencies are required (Python `>= 3.10` stdlib only).

## Usage

### Run without coverage (worst-case CRAP)
```bash
pycrap src
```

### Run with an existing coverage report
```bash
# coverage.py JSON
pycrap src --coverage coverage.json --format json --only-failing

# Cobertura XML (e.g. pytest --cov=src --cov-report=xml)
pycrap src --coverage coverage.xml --format markdown
```

### Run pytest + coverage automatically
```bash
pycrap src --run-pytest --format json --only-failing --fail-on-threshold
```

> Requires `coverage` and `pytest` to be installed in the same Python environment. If you run them in separate `pipx` environments, generate `coverage.json` or `coverage.xml` first and pass `--coverage`.

### Run directly without installing
```bash
PYTHONPATH=src python3 -m pycrap src --format json --top 10 --no-lines
```

## Options

| Flag | Purpose |
| :--- | :--- |
| `--coverage PATH` | Load line coverage from coverage.py `.json` or Cobertura `.xml`. |
| `--run-pytest` | Run `coverage run -m pytest` in a temp directory and analyze fresh coverage. |
| `--pytest-args STR` | Extra arguments forwarded to `pytest` (quoted string). |
| `--threshold FLOAT` | Failing CRAP threshold (default: `30`). |
| `--default-coverage FLOAT` | Assumed coverage `0.0–1.0` when coverage is unknown (default: `0.0`). |
| `--format {text,json,markdown}` | Output format (default: `text`). |
| `--compact` | Minify JSON output to reduce tokens. |
| `--no-lines` | Omit `covered_lines` / `missed_lines` arrays from JSON output. |
| `--only-failing` | Show only functions exceeding `--threshold`. |
| `--top N` | Limit output to the top `N` functions after sorting. |
| `--sort {crap,complexity,coverage,loc,file}` | Sort order (default: `crap`). |
| `--exclude GLOB` | Repeatable glob pattern to exclude. |
| `--include-tests` | Include `test_*.py`, `*_test.py`, and `conftest.py`. |
| `--fail-on-threshold` | Exit `1` if any function exceeds `--threshold`. |
| `-o, --output PATH` | Write report to a file instead of stdout. |

## Exit Codes

- `0`: Analysis succeeded (and no function exceeded `--threshold` when `--fail-on-threshold` is set).
- `1`: One or more functions exceeded `--threshold` (with `--fail-on-threshold`).
- `2`: Invalid arguments, missing path, unreadable/unsupported coverage file, or coverage runner failure.

## Coding Agent Workflow

1. Run `pycrap src --coverage coverage.json --format json --compact --only-failing --top 10 --fail-on-threshold`.
2. If exit code is `0`, stop—all functions meet the threshold.
3. For each item in `functions`:
   - `recommendation == "add_tests"`: write targeted tests covering `missed_lines` until coverage reaches `coverage_needed_for_threshold`.
   - `recommendation == "refactor_required"`: `complexity > threshold`, so even 100% coverage won't pass—split the function into smaller helpers.
   - `recommendation == "refactor_and_test"`: reduce branching complexity and add tests for `missed_lines`.
   - `recommendation == "measure_coverage_or_refactor"`: provide a coverage report or reduce complexity.
4. Re-run step 1 to verify CRAP drops at or below `--threshold`.
