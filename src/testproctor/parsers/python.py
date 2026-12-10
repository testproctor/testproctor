"""Parse pytest test modules with the stdlib ``ast`` module."""

from __future__ import annotations

import ast
from typing import Iterable

from testproctor.model import (
    Assertion,
    ExceptionHandler,
    MockTarget,
    SkipMarker,
    TestCase,
    TestFile,
)


def parse_python_tests(path: str, source: str) -> TestFile:
    """Parse ``source`` into a ``TestFile``. On syntax errors, return empty tests."""
    if not source.strip():
        return TestFile(path=path, tests=(), source=source)
    try:
        tree = ast.parse(source, filename=path)
    except SyntaxError:
        return TestFile(path=path, tests=(), source=source)

    file_imports = tuple(_collect_imports(tree))
    tests: list[TestCase] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if _is_test_function(node.name):
                tests.append(
                    _function_to_case(node, qualname=node.name, file_imports=file_imports)
                )
        elif isinstance(node, ast.ClassDef) and _is_test_class(node.name):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and _is_test_function(
                    item.name
                ):
                    tests.append(
                        _function_to_case(
                            item,
                            qualname=f"{node.name}.{item.name}",
                            file_imports=file_imports,
                        )
                    )
    return TestFile(
        path=path,
        tests=tuple(tests),
        source=source,
        imported_modules=file_imports,
    )


def _is_test_function(name: str) -> bool:
    return name.startswith("test_")


def _is_test_class(name: str) -> bool:
    return name.startswith("Test")


def _function_to_case(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    *,
    qualname: str,
    file_imports: tuple[str, ...],
) -> TestCase:
    return TestCase(
        qualname=qualname,
        name=node.name,
        line=node.lineno,
        assertions=tuple(_collect_assertions(node)),
        skips=tuple(_collect_skips(node)),
        exception_handlers=tuple(_collect_exception_handlers(node)),
        mocks=tuple(_collect_mocks(node)),
        imported_modules=file_imports,
    )


def _collect_imports(tree: ast.AST) -> list[str]:
    modules: list[str] = []
    for node in getattr(tree, "body", []):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                modules.append(node.module)
                for alias in node.names:
                    if alias.name != "*":
                        modules.append(f"{node.module}.{alias.name}")
    return modules


def _collect_assertions(node: ast.AST) -> list[Assertion]:
    found: list[Assertion] = []
    for child in ast.walk(node):
        if isinstance(child, ast.Assert):
            expected, trivial = _assert_meta(child.test)
            found.append(
                Assertion(
                    kind="assert",
                    line=child.lineno,
                    text=_snippet(child),
                    expected=expected,
                    trivial=trivial,
                )
            )
        elif isinstance(child, (ast.With, ast.AsyncWith)):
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


def _assert_meta(test: ast.expr) -> tuple[str | None, bool]:
    """Return (expected_repr, is_trivial) for an assert test expression."""
    if isinstance(test, ast.Constant) and test.value is True:
        return ("True", True)
    if isinstance(test, ast.Compare) and len(test.ops) == 1 and len(test.comparators) == 1:
        op = test.ops[0]
        right = test.comparators[0]
        expected = _snippet(right)
        # `x is not None` / `x != None`
        if isinstance(op, ast.IsNot) and isinstance(right, ast.Constant) and right.value is None:
            return (expected, True)
        if isinstance(op, ast.NotEq) and isinstance(right, ast.Constant) and right.value is None:
            return (expected, True)
        if isinstance(op, (ast.Eq, ast.NotEq, ast.Is, ast.IsNot, ast.Lt, ast.LtE, ast.Gt, ast.GtE)):
            return (expected, False)
        return (expected, False)
    # bare `assert x` — weak but not always trivial; only flag True/None patterns above
    return (None, False)


def _context_assertion_kind(expr: ast.expr) -> str | None:
    """Detect pytest.raises / pytest.warns style context managers."""
    if not isinstance(expr, ast.Call):
        return None
    name = _call_name(expr.func)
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
    if isinstance(dec, ast.Attribute):
        kind = _mark_kind(dec)
        if kind:
            return SkipMarker(kind=kind, line=line, unconditional=True)
        return None
    if isinstance(dec, ast.Call):
        if isinstance(dec.func, ast.Attribute):
            kind = _mark_kind(dec.func)
            if kind == "skipif":
                unconditional = _is_literal_true(dec.args[0]) if dec.args else False
                return SkipMarker(kind="skipif", line=line, unconditional=unconditional)
            if kind:
                return SkipMarker(kind=kind, line=line, unconditional=True)
        name = _call_name(dec.func)
        if name.endswith("skipif") or name == "skipif":
            unconditional = _is_literal_true(dec.args[0]) if dec.args else False
            return SkipMarker(kind="skipif", line=line, unconditional=unconditional)
    return None


def _mark_kind(attr: ast.Attribute) -> str | None:
    if attr.attr not in {"skip", "xfail", "skipif"}:
        return None
    value = attr.value
    if isinstance(value, ast.Attribute) and value.attr == "mark":
        return attr.attr
    if isinstance(value, ast.Name) and value.id == "mark":
        return attr.attr
    return None


def _is_literal_true(node: ast.expr) -> bool:
    return isinstance(node, ast.Constant) and node.value is True


def _collect_exception_handlers(node: ast.AST) -> list[ExceptionHandler]:
    handlers: list[ExceptionHandler] = []
    for child in ast.walk(node):
        if not isinstance(child, ast.ExceptHandler):
            continue
        silenced = _is_silenced_body(child.body)
        catches_broad = _is_broad_except(child.type)
        handlers.append(
            ExceptionHandler(
                line=child.lineno,
                silenced=silenced,
                catches_broad=catches_broad,
            )
        )
    return handlers


def _is_silenced_body(body: list[ast.stmt]) -> bool:
    if not body:
        return True
    if len(body) == 1:
        stmt = body[0]
        if isinstance(stmt, ast.Pass):
            return True
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant):
            if stmt.value.value is Ellipsis or stmt.value.value is None:
                return True
        if isinstance(stmt, ast.Return) and stmt.value is None:
            return True
        if isinstance(stmt, ast.Return) and isinstance(stmt.value, ast.Constant):
            if stmt.value.value is None:
                return True
    return False


def _is_broad_except(type_node: ast.expr | None) -> bool:
    if type_node is None:
        return True
    if isinstance(type_node, ast.Name) and type_node.id in {"Exception", "BaseException"}:
        return True
    if isinstance(type_node, ast.Tuple):
        return any(_is_broad_except(elt) for elt in type_node.elts)
    return False


def _collect_mocks(node: ast.AST) -> list[MockTarget]:
    mocks: list[MockTarget] = []
    for child in ast.walk(node):
        if not isinstance(child, ast.Call):
            continue
        name = _call_name(child.func)
        if not _is_patch_call(name):
            continue
        target = _patch_target(child)
        if target:
            mocks.append(MockTarget(line=child.lineno, target=target))
    return mocks


def _is_patch_call(name: str) -> bool:
    leaf = name.rsplit(".", 1)[-1]
    return leaf in {"patch", "patch_object"} or name.endswith(".patch") or name in {
        "mocker.patch",
        "monkeypatch.setattr",
    }


def _patch_target(call: ast.Call) -> str | None:
    name = _call_name(call.func)
    # patch("module.Class.method") or patch.object(Class, "method")
    if name.endswith("patch_object") or name.endswith(".patch.object"):
        if call.args:
            return _snippet(call.args[0])
        return None
    if name.endswith("setattr") and "monkeypatch" in name:
        if len(call.args) >= 2:
            return f"{_snippet(call.args[0])}.{_snippet(call.args[1]).strip(chr(34)).strip(chr(39))}"
        return None
    if call.args:
        arg0 = call.args[0]
        if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
            return arg0.value
        return _snippet(arg0)
    for kw in call.keywords:
        if kw.arg in {"target", "name"} and isinstance(kw.value, ast.Constant):
            if isinstance(kw.value.value, str):
                return kw.value.value
    return None


def _snippet(node: ast.AST) -> str:
    try:
        return ast.unparse(node)
    except Exception:  # noqa: BLE001 — best-effort display
        return type(node).__name__


def index_tests(tests: Iterable[TestCase]) -> dict[str, TestCase]:
    return {t.qualname: t for t in tests}
