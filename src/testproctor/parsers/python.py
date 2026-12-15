"""Parse pytest test modules with the stdlib ``ast`` module."""

from __future__ import annotations

import ast
from collections.abc import Iterable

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
    helpers = _assertion_helpers(tree)
    tests: list[TestCase] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if _is_test_function(node.name):
                tests.append(
                    _function_to_case(
                        node, qualname=node.name, file_imports=file_imports, helpers=helpers
                    )
                )
        elif isinstance(node, ast.ClassDef) and _is_test_class(node):
            class_helpers = helpers | _assertion_helpers(node)
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and _is_test_function(
                    item.name
                ):
                    tests.append(
                        _function_to_case(
                            item,
                            qualname=f"{node.name}.{item.name}",
                            file_imports=file_imports,
                            helpers=class_helpers,
                        )
                    )
    return TestFile(
        path=path,
        tests=tuple(tests),
        source=source,
        imported_modules=file_imports,
        import_aliases=tuple(_collect_aliases(tree)),
    )


def _collect_aliases(tree: ast.Module) -> list[tuple[str, str]]:
    aliases: list[tuple[str, str]] = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                local = alias.asname or alias.name.split(".", 1)[0]
                aliases.append((local, alias.name if alias.asname else local))
        elif isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                if alias.name != "*":
                    aliases.append((alias.asname or alias.name, f"{node.module}.{alias.name}"))
    return aliases


def _is_test_function(name: str) -> bool:
    return name.startswith("test")


def _is_test_class(node: ast.ClassDef) -> bool:
    if node.name.startswith("Test"):
        return True
    # unittest.TestCase subclasses with any name
    return any(_call_name(b).endswith("TestCase") for b in node.bases)


def _function_to_case(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    *,
    qualname: str,
    file_imports: tuple[str, ...],
    helpers: frozenset[str] = frozenset(),
) -> TestCase:
    walker = _BodyWalker(helpers)
    for stmt in node.body:
        walker.visit(stmt)
    skips = [m for m in (_skip_from_decorator(d) for d in node.decorator_list) if m]
    return TestCase(
        qualname=qualname,
        name=node.name,
        line=node.lineno,
        assertions=tuple(walker.assertions),
        skips=tuple([*skips, *walker.skips]),
        exception_handlers=tuple(walker.handlers),
        mocks=tuple(_collect_mocks(node)),
        imported_modules=file_imports,
        cases=_parametrize_rows(node.decorator_list),
    )


def _parametrize_rows(decorators: list[ast.expr]) -> tuple[tuple[str, ...], ...]:
    """Literal rows of ``@pytest.mark.parametrize(names, [rows...])`` decorators."""
    rows: list[tuple[str, ...]] = []
    for dec in decorators:
        if not isinstance(dec, ast.Call) or not _call_name(dec.func).endswith("parametrize"):
            continue
        values = dec.args[1] if len(dec.args) > 1 else next(
            (kw.value for kw in dec.keywords if kw.arg == "argvalues"), None
        )
        if not isinstance(values, (ast.List, ast.Tuple)):
            continue  # generated table: not analysed
        for row in values.elts:
            if isinstance(row, ast.Call) and _call_name(row.func).endswith("param"):
                row = ast.Tuple(elts=list(row.args), ctx=ast.Load())
            elements = row.elts if isinstance(row, (ast.Tuple, ast.List)) else [row]
            rows.append(tuple(_snippet(e) for e in elements))
    return tuple(rows)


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


def _assertion_helpers(scope: ast.Module | ast.ClassDef) -> frozenset[str]:
    """Names of non-test functions in ``scope`` that contain assertions."""
    names: set[str] = set()
    for node in scope.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if _is_test_function(node.name):
            continue
        walker = _BodyWalker(frozenset())
        for stmt in node.body:
            walker.visit(stmt)
        if walker.assertions:
            names.add(node.name)
    return frozenset(names)


_CONDITIONAL_NODES = (ast.If, ast.IfExp, ast.ExceptHandler, ast.BoolOp, ast.While, ast.Match)
_FAIL_CALLS = frozenset({"pytest.fail", "fail", "self.fail"})


class _BodyWalker:
    """Collect assertions, skips and exception handlers from a function body.

    Tracks whether a node is reachable (``if False:`` blocks are dead code) and
    whether it runs conditionally (skip inside ``if`` / ``except`` is not
    unconditional).
    """

    def __init__(self, helpers: frozenset[str]) -> None:
        self.helpers = helpers
        self.assertions: list[Assertion] = []
        self.skips: list[SkipMarker] = []
        self.handlers: list[ExceptionHandler] = []

    def visit(self, node: ast.AST, *, conditional: bool = False) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            return  # nested definitions are not executed by the test itself
        if isinstance(node, ast.If) and _is_falsy_constant(node.test):
            for stmt in node.orelse:
                self.visit(stmt, conditional=conditional)
            return
        if isinstance(node, (ast.Try, getattr(ast, "TryStar", ast.Try))):
            self._visit_try(node, conditional=conditional)
            return
        if isinstance(node, ast.Assert):
            expected, trivial = _assert_meta(node.test)
            self.assertions.append(
                Assertion(
                    kind="assert",
                    line=node.lineno,
                    text=f"assert {_snippet(node.test)}",
                    expected=expected,
                    trivial=trivial,
                    head=_assert_head(node.test),
                    subject=_assert_subject(node.test),
                )
            )
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            for item in node.items:
                self._visit_with_item(node, item.context_expr)
        elif isinstance(node, ast.Call):
            self._visit_call(node, conditional=conditional)

        child_conditional = conditional or isinstance(node, _CONDITIONAL_NODES)
        for child in ast.iter_child_nodes(node):
            if isinstance(node, ast.If) and child is node.test:
                self.visit(child, conditional=conditional)
                continue
            self.visit(child, conditional=child_conditional)

    def _visit_try(self, node: ast.Try, *, conditional: bool) -> None:
        expects_raise = _ends_with_failure(node.body) or _contains_failure(node.orelse)
        for stmt in node.body:
            self.visit(stmt, conditional=conditional)
        for handler in node.handlers:
            self.handlers.append(
                ExceptionHandler(
                    line=handler.lineno,
                    silenced=_is_silenced_body(handler.body) and not expects_raise,
                    catches_broad=_is_broad_except(handler.type),
                )
            )
            for stmt in handler.body:
                self.visit(stmt, conditional=True)
        for stmt in [*node.orelse, *node.finalbody]:
            self.visit(stmt, conditional=conditional)

    def _visit_with_item(self, node: ast.With | ast.AsyncWith, expr: ast.expr) -> None:
        kind = _context_assertion_kind(expr)
        if kind:
            self.assertions.append(
                Assertion(
                    kind=kind,
                    line=node.lineno,
                    text=_snippet(expr),
                    expected=_raises_expected(expr) if kind == "raises" else None,
                    head=_call_name(expr.func) if isinstance(expr, ast.Call) else kind,
                )
            )
            return
        if isinstance(expr, ast.Call) and _call_name(expr.func).rsplit(".", 1)[-1] == "suppress":
            self.handlers.append(
                ExceptionHandler(
                    line=node.lineno,
                    silenced=True,
                    catches_broad=any(_is_broad_except(a) for a in expr.args) or not expr.args,
                )
            )

    def _visit_call(self, node: ast.Call, *, conditional: bool) -> None:
        name = _call_name(node.func)
        leaf = name.rsplit(".", 1)[-1]
        if name in {"skip", "pytest.skip", "self.skipTest"}:
            self.skips.append(SkipMarker(kind="skip", line=node.lineno, unconditional=not conditional))
            return
        if name in {"xfail", "pytest.xfail"}:
            self.skips.append(
                SkipMarker(kind="xfail", line=node.lineno, unconditional=not conditional)
            )
            return
        if leaf.startswith("assert") or leaf.startswith("assert_"):
            kind = "raises" if leaf in {"assertRaises", "assertRaisesRegex"} else "call"
            first = _snippet(node.args[0]) if node.args else ""
            self.assertions.append(
                Assertion(
                    kind=kind,
                    line=node.lineno,
                    text=_snippet(node),
                    expected=_snippet(node.args[1]) if len(node.args) > 1 else None,
                    head=f"{name}({first}" if kind == "call" else name,
                    subject=first,
                )
            )
        elif name in _FAIL_CALLS:
            self.assertions.append(Assertion(kind="fail", line=node.lineno, text=_snippet(node)))
        elif name in self.helpers or (name.startswith("self.") and leaf in self.helpers):
            self.assertions.append(Assertion(kind="helper", line=node.lineno, text=_snippet(node)))


_OP_SYMBOLS = {
    ast.Eq: "==", ast.NotEq: "!=", ast.Is: "is", ast.IsNot: "is not", ast.Lt: "<",
    ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.In: "in", ast.NotIn: "not in",
}


def _assert_head(test: ast.expr) -> str:
    if isinstance(test, ast.Compare) and len(test.ops) == 1:
        return f"assert {_snippet(test.left)} {_OP_SYMBOLS.get(type(test.ops[0]), '?')}"
    return f"assert {_snippet(test)}"


def _assert_subject(test: ast.expr) -> str:
    if isinstance(test, ast.Compare):
        return _snippet(test.left)
    if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
        return _snippet(test.operand)
    return _snippet(test)


def _is_falsy_constant(node: ast.expr) -> bool:
    return isinstance(node, ast.Constant) and not node.value


def _is_failure_stmt(stmt: ast.stmt) -> bool:
    """``pytest.fail(...)``, ``assert False`` or ``raise AssertionError``."""
    if isinstance(stmt, ast.Raise) and stmt.exc is not None:
        exc = stmt.exc.func if isinstance(stmt.exc, ast.Call) else stmt.exc
        return _call_name(exc) == "AssertionError"
    if isinstance(stmt, ast.Assert) and _is_falsy_constant(stmt.test):
        return True
    if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
        return _call_name(stmt.value.func) in _FAIL_CALLS
    return False


def _ends_with_failure(body: list[ast.stmt]) -> bool:
    return bool(body) and _is_failure_stmt(body[-1])


def _contains_failure(body: list[ast.stmt]) -> bool:
    return any(_is_failure_stmt(s) for s in body)


def _assert_meta(test: ast.expr) -> tuple[str | None, bool]:
    """Return (expected_repr, is_trivial) for an assert test expression."""
    if isinstance(test, ast.Constant):
        return (_snippet(test), bool(test.value))
    if isinstance(test, ast.Compare) and len(test.ops) == 1 and len(test.comparators) == 1:
        op = test.ops[0]
        right = test.comparators[0]
        expected = _snippet(right)
        # `x is not None` / `x != None`
        if isinstance(op, (ast.IsNot, ast.NotEq)) and isinstance(right, ast.Constant) and right.value is None:
            return (expected, True)
        # tautology: `x == x`
        if isinstance(op, (ast.Eq, ast.Is, ast.LtE, ast.GtE)) and _snippet(test.left) == expected:
            return (expected, True)
        return (expected, False)
    # bare `assert x` — weak but not always trivial; only flag True/None patterns above
    return (None, False)


def _raises_expected(expr: ast.expr) -> str | None:
    if isinstance(expr, ast.Call) and expr.args:
        return _snippet(expr.args[0])
    return None


def _context_assertion_kind(expr: ast.expr) -> str | None:
    """Detect pytest.raises / pytest.warns / assertRaises style context managers."""
    if not isinstance(expr, ast.Call):
        return None
    name = _call_name(expr.func)
    leaf = name.rsplit(".", 1)[-1]
    if name in {"raises", "pytest.raises"} or leaf in {"assertRaises", "assertRaisesRegex"}:
        return "raises"
    if name in {"warns", "pytest.warns", "deprecated_call", "pytest.deprecated_call"} or leaf in {
        "assertWarns",
        "assertWarnsRegex",
        "assertLogs",
    }:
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
                return SkipMarker(kind=kind, line=line, unconditional=_marker_unconditional(dec))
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


def _marker_unconditional(dec: ast.Call) -> bool:
    """skip/xfail with a condition (positional or ``condition=``) is conditional."""
    condition = dec.args[0] if dec.args else None
    for kw in dec.keywords:
        if kw.arg == "condition":
            condition = kw.value
    if condition is None:
        return True
    if isinstance(condition, ast.Constant) and isinstance(condition.value, str):
        return True  # @pytest.mark.skip("reason") positional reason
    return _is_literal_true(condition)


def _is_literal_true(node: ast.expr) -> bool:
    return isinstance(node, ast.Constant) and node.value is True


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
    return (
        leaf in {"patch", "patch_object"}
        or name.endswith((".patch", "patch.object"))
        or name in {"mocker.patch", "monkeypatch.setattr"}
    )


def _patch_target(call: ast.Call) -> str | None:
    name = _call_name(call.func)
    # patch("module.Class.method") or patch.object(Class, "method")
    if name.endswith("patch_object") or name.endswith("patch.object"):
        if len(call.args) >= 2 and isinstance(call.args[1], ast.Constant):
            return f"{_snippet(call.args[0])}.{call.args[1].value}"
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
