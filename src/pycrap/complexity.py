"""AST-based McCabe cyclomatic complexity analyzer for Python source files."""

from __future__ import annotations

import ast
from pathlib import Path

from .models import FunctionMetrics

_SIMPLE_BRANCH_NODES = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.ExceptHandler,
    ast.IfExp,
)


def _is_catchall_case(case: ast.match_case) -> bool:
    """Return True if a match case is an unguarded wildcard/capture pattern."""
    return (
        case.guard is None
        and isinstance(case.pattern, ast.MatchAs)
        and case.pattern.pattern is None
    )


def _node_branch_increment(node: ast.AST) -> int:
    """Return the cyclomatic complexity increment contributed by a single AST node."""
    if isinstance(node, _SIMPLE_BRANCH_NODES):
        return 1
    if isinstance(node, ast.BoolOp):
        return max(0, len(node.values) - 1)
    if isinstance(node, ast.comprehension):
        return 1 + len(node.ifs)
    if isinstance(node, ast.match_case):
        increment = 0 if _is_catchall_case(node) else 1
        return increment + (1 if node.guard is not None else 0)
    return 0


def _count_branches(nodes: list[ast.stmt] | list[ast.AST]) -> int:
    """Count decision points within a sequence of AST nodes, skipping nested scopes."""
    total = 0
    stack: list[ast.AST] = list(nodes)
    while stack:
        current = stack.pop()
        if isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        total += _node_branch_increment(current)
        stack.extend(ast.iter_child_nodes(current))
    return total


def _function_complexity(func_node: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    """Compute McCabe cyclomatic complexity for a single function/method AST node."""
    return 1 + _count_branches(func_node.body)


def _function_kind(node: ast.FunctionDef | ast.AsyncFunctionDef, in_class: bool) -> str:
    """Determine whether a function node is a sync/async function or method."""
    is_async = isinstance(node, ast.AsyncFunctionDef)
    if in_class:
        return "async_method" if is_async else "method"
    return "async_function" if is_async else "function"


class _ComplexityVisitor(ast.NodeVisitor):
    """Collect FunctionMetrics for every function and method in an AST module."""

    def __init__(self, file_label: str) -> None:
        self._file_label = file_label
        self._scope: list[tuple[str, str]] = []  # (name, "class" | "func")
        self.results: list[FunctionMetrics] = []

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._scope.append((node.name, "class"))
        self.generic_visit(node)
        self._scope.pop()

    def _visit_func(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        in_class = bool(self._scope) and self._scope[-1][1] == "class"
        prefix = ".".join(name for name, _ in self._scope)
        qualname = f"{prefix}.{node.name}" if prefix else node.name
        end_lineno = getattr(node, "end_lineno", None) or node.lineno

        self.results.append(
            FunctionMetrics(
                file=self._file_label,
                name=node.name,
                qualname=qualname,
                kind=_function_kind(node, in_class=in_class),
                lineno=node.lineno,
                end_lineno=end_lineno,
                complexity=_function_complexity(node),
            )
        )

        self._scope.append((node.name, "func"))
        self.generic_visit(node)
        self._scope.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_func(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_func(node)


def analyze_source_complexity(source: str, file_label: str = "<string>") -> list[FunctionMetrics]:
    """Parse Python source code and return complexity metrics for all functions/methods."""
    tree = ast.parse(source, filename=file_label)
    visitor = _ComplexityVisitor(file_label=file_label)
    visitor.visit(tree)
    return visitor.results


def analyze_file_complexity(path: Path, display_path: str | None = None) -> list[FunctionMetrics]:
    """Read and analyze a single Python file for cyclomatic complexity."""
    source = path.read_text(encoding="utf-8")
    label = display_path if display_path is not None else str(path)
    return analyze_source_complexity(source, file_label=label)
