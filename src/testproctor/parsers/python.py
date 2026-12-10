"""Parse pytest test modules with the stdlib ``ast`` module."""

from __future__ import annotations

import ast
from typing import Iterable

from testproctor.model import Assertion, SkipMarker, TestCase, TestFile


def parse_python_tests(path: str, source: str) -> TestFile:
    """Parse ``source`` into a ``TestFile``. On syntax errors, return empty tests."""
    if not source.strip():
        return TestFile(path=path, tests=(), source=source)
    try:
        tree = ast.parse(source, filename=path)
    except SyntaxError:
        return TestFile(path=path, tests=(), source=source)

    tests: list[TestCase] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if _is_test_function(node.name):
                tests.append(_function_to_case(node, qualname=node.name))
        elif isinstance(node, ast.ClassDef) and _is_test_class(node.name):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and _is_test_function(
                    item.name
                ):
                    tests.append(
                        _function_to_case(item, qualname=f"{node.name}.{item.name}")
                    )
    return TestFile(path=path, tests=tuple(tests), source=source)


def _is_test_function(name: str) -> bool:
    return name.startswith("test_")


def _is_test_class(name: str) -> bool:
    return name.startswith("Test")


def _function_to_case(
    node: ast.FunctionDef | ast.AsyncFunctionDef, *, qualname: str
) -> TestCase:
    assertions = tuple(_collect_assertions(node))
    skips = tuple(_collect_skips(node))
    return TestCase(
        qualname=qualname,
        name=node.name,
        line=node.lineno,
        assertions=assertions,
        skips=skips,
    )


def _collect_assertions(node: ast.AST) -> list[Assertion]:
    found: list[Assertion] = []
    for child in ast.walk(node):
        if isinstance(child, ast.Assert):
            found.append(
                Assertion(
                    kind="assert",
                    line=child.lineno,
                    text=_snippet(child),
                )
            )
        elif isinstance(child, ast.With):
            for item in child.items:
                kind = _context_assertion_kind(item.context_expr)
                if kind:
                    found.append(
                        Assertion(
                            kind=kind,
                            line=child.lineno,
                            text=_snippet(item.context_expr),
                        )
                    )
        elif isinstance(child, ast.AsyncWith):
            for item in child.items:
                kind = _context_assertion_kind(item.context_expr)
                if kind:
                    found.append(
                        Assertion(
                            kind=kind,
                            line=child.lineno,
                            text=_snippet(item.context_expr),
                        )
                    )
    return found


def _context_assertion_kind(expr: ast.expr) -> str | None:
    """Detect pytest.raises / pytest.warns / raises(...) style context managers."""
    call = expr
    if not isinstance(call, ast.Call):
        return None
    name = _call_name(call.func)
    if name in {"raises", "pytest.raises"}:
        return "raises"
    if name in {"warns", "pytest.warns", "deprecated_call", "pytest.deprecated_call"}:
        return "warns"
    return None


def _call_name(func: ast.expr) -> str:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        parts: list[str] = []
        cur: ast.expr = func
        while isinstance(cur, ast.Attribute):
            parts.append(cur.attr)
            cur = cur.value
        if isinstance(cur, ast.Name):
            parts.append(cur.id)
        return ".".join(reversed(parts))
    return ""


def _collect_skips(node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[SkipMarker]:
    markers: list[SkipMarker] = []
    for dec in node.decorator_list:
        marker = _skip_from_decorator(dec)
        if marker:
            markers.append(marker)
    # Also scan body for pytest.skip() calls
    for child in ast.walk(node):
        if isinstance(child, ast.Call):
            name = _call_name(child.func)
            if name in {"skip", "pytest.skip"}:
                markers.append(
                    SkipMarker(kind="skip", line=child.lineno, unconditional=True)
                )
            elif name in {"xfail", "pytest.xfail"}:
                markers.append(
                    SkipMarker(kind="xfail", line=child.lineno, unconditional=True)
                )
    return markers


def _skip_from_decorator(dec: ast.expr) -> SkipMarker | None:
    line = getattr(dec, "lineno", 1)
    # @pytest.mark.skip / @pytest.mark.xfail
    if isinstance(dec, ast.Attribute):
        kind = _mark_kind(dec)
        if kind:
            return SkipMarker(kind=kind, line=line, unconditional=True)
        return None
    if isinstance(dec, ast.Call):
        # @pytest.mark.skip(...) / @pytest.mark.skipif(...)
        if isinstance(dec.func, ast.Attribute):
            kind = _mark_kind(dec.func)
            if kind == "skipif":
                unconditional = _is_literal_true(dec.args[0]) if dec.args else False
                return SkipMarker(kind="skipif", line=line, unconditional=unconditional)
            if kind:
                return SkipMarker(kind=kind, line=line, unconditional=True)
        # @pytest.mark.skipif(True)
        name = _call_name(dec.func)
        if name.endswith("skipif") or name == "skipif":
            unconditional = _is_literal_true(dec.args[0]) if dec.args else False
            return SkipMarker(kind="skipif", line=line, unconditional=unconditional)
    return None


def _mark_kind(attr: ast.Attribute) -> str | None:
    """Return skip/xfail/skipif if this is pytest.mark.<kind>."""
    if attr.attr not in {"skip", "xfail", "skipif"}:
        return None
    # Accept pytest.mark.skip or mark.skip
    value = attr.value
    if isinstance(value, ast.Attribute) and value.attr == "mark":
        return attr.attr
    if isinstance(value, ast.Name) and value.id == "mark":
        return attr.attr
    return None


def _is_literal_true(node: ast.expr) -> bool:
    return isinstance(node, ast.Constant) and node.value is True


def _snippet(node: ast.AST) -> str:
    try:
        return ast.unparse(node)
    except Exception:  # noqa: BLE001 — best-effort display
        return type(node).__name__


def index_tests(tests: Iterable[TestCase]) -> dict[str, TestCase]:
    return {t.qualname: t for t in tests}
