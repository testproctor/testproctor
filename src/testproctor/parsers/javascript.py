"""Parse Jest / Vitest test modules with tree-sitter."""

from __future__ import annotations

import re
from pathlib import Path

from tree_sitter import Language, Node, Parser

from testproctor.model import (
    Assertion,
    ExceptionHandler,
    MockTarget,
    SkipMarker,
    TestCase,
    TestFile,
)

_TEST_CALLEES = frozenset({"test", "it", "fit", "xit", "xtest"})
_DESCRIBE_CALLEES = frozenset({"describe", "fdescribe", "xdescribe"})
# Matchers that say almost nothing about behaviour on their own.
_TRIVIAL_MATCHERS = frozenset({"toBeDefined", "toBeTruthy"})
# ...and their negated forms: `.not.toBeNull()` is as weak as `toBeDefined()`.
_TRIVIAL_NEGATED = frozenset({"toBeNull", "toBeUndefined", "toBeFalsy"})
_NO_ARG_MATCHERS = _TRIVIAL_MATCHERS | _TRIVIAL_NEGATED | frozenset({"toBeNaN"})
_EXPECT_MODIFIERS = frozenset({"not", "resolves", "rejects", "to", "be", "been", "have", "eventually"})
_VALUE_MATCHERS = frozenset(
    {
        "toBe",
        "toEqual",
        "toStrictEqual",
        "toBeCloseTo",
        "toContain",
        "toMatch",
        "toThrow",
        "toHaveBeenCalled",
        "toHaveBeenCalledWith",
        "toHaveLength",
        "toMatchObject",
    }
)


def parse_javascript_tests(path: str, source: str) -> TestFile:
    """Parse Jest/Vitest source into the common ``TestFile`` model."""
    if not source.strip():
        return TestFile(path=path, tests=(), source=source)
    language = _language_for(path)
    parser = Parser(language)
    tree = parser.parse(source.encode("utf-8"))
    root = tree.root_node
    imports = tuple(_collect_imports(root, source))
    file_mocks = tuple(_collect_module_mocks(root, source))
    helpers = _assertion_helpers(root, source)
    tests: list[TestCase] = []
    _walk_tests(
        root,
        source,
        tests,
        describe_stack=[],
        file_imports=imports,
        file_mocks=file_mocks,
        helpers=helpers,
    )
    return TestFile(
        path=path,
        tests=tuple(tests),
        source=source,
        imported_modules=imports,
        import_aliases=tuple(_collect_aliases(root, source)),
    )


def _language_for(path: str) -> Language:
    suffix = Path(path).suffix.lower()
    if suffix in {".ts", ".tsx", ".mts", ".cts"}:
        import tree_sitter_typescript as tstype

        # .tsx uses TSX grammar; plain .ts uses typescript
        if suffix == ".tsx":
            return Language(tstype.language_tsx())
        return Language(tstype.language_typescript())
    import tree_sitter_javascript as tsjs

    return Language(tsjs.language())


def _walk_tests(
    node: Node,
    source: str,
    out: list[TestCase],
    *,
    describe_stack: list[str],
    file_imports: tuple[str, ...],
    file_mocks: tuple[MockTarget, ...] = (),
    skipped_at: int | None = None,
    helpers: frozenset[str] = frozenset(),
) -> None:
    if node.type == "call_expression":
        callee, curried_skip = _effective_callee(node)
        if (
            callee in _DESCRIBE_CALLEES
            or callee.endswith(".describe")
            or callee.split(".", 1)[0] == "describe"
        ):
            title = _first_string_arg(node, source) or "describe"
            body = _callback_body(node)
            line = node.start_point[0] + 1
            is_skipped = callee == "xdescribe" or callee in {"describe.skip", "describe.todo"}
            if body is not None:
                _walk_tests(
                    body,
                    source,
                    out,
                    describe_stack=[*describe_stack, title],
                    file_imports=file_imports,
                    file_mocks=file_mocks,
                    skipped_at=line if is_skipped else skipped_at,
                    helpers=helpers,
                )
            return
        kind = _test_call_kind(callee)
        if kind is not None:
            title = _first_string_arg(node, source) or "anonymous"
            qual = ".".join([*describe_stack, title]) if describe_stack else title
            body = _callback_body(node)
            assertions: list[Assertion] = []
            skips: list[SkipMarker] = []
            handlers: list[ExceptionHandler] = []
            mocks: list[MockTarget] = list(file_mocks)
            if skipped_at is not None:
                skips.append(SkipMarker(kind="skip", line=skipped_at, unconditional=True))
            if kind in {"skip", "todo"}:
                skips.append(
                    SkipMarker(
                        kind="skip",
                        line=node.start_point[0] + 1,
                        unconditional=not curried_skip,
                    )
                )
            if body is not None:
                _collect_from_body(body, source, assertions, skips, handlers, mocks, helpers)
            out.append(
                TestCase(
                    qualname=qual,
                    name=title,
                    line=node.start_point[0] + 1,
                    assertions=tuple(assertions),
                    skips=tuple(skips),
                    exception_handlers=tuple(handlers),
                    mocks=tuple(mocks),
                    imported_modules=file_imports,
                    cases=_each_rows(node, source),
                )
            )
            return

    for child in node.children:
        _walk_tests(
            child,
            source,
            out,
            describe_stack=describe_stack,
            file_imports=file_imports,
            file_mocks=file_mocks,
            skipped_at=skipped_at,
            helpers=helpers,
        )


_CURRIED = frozenset({"each", "skipIf", "runIf", "for", "concurrent", "sequential"})


def _each_rows(node: Node, source: str) -> tuple[tuple[str, ...], ...]:
    """Literal rows of ``test.each([...])(name, fn)``; empty for anything else."""
    func = node.child_by_field_name("function")
    if func is None or func.type != "call_expression":
        return ()
    if not _callee_name(func).endswith(".each"):
        return ()
    args = func.child_by_field_name("arguments")
    if args is None or not args.named_children or args.named_children[0].type != "array":
        return ()  # tagged template tables or generated data: not analysed
    rows = []
    for row in args.named_children[0].named_children:
        if row.type == "comment":
            continue
        elements = [c for c in row.named_children if c.type != "comment"] if row.type == "array" else [row]
        rows.append(tuple(" ".join(_node_text(e, source).split()) for e in elements))
    return tuple(rows)


def _effective_callee(node: Node) -> tuple[str, bool]:
    """Resolve curried forms: ``test.each(rows)(name, fn)`` / ``test.skipIf(c)(name, fn)``.

    Returns (callee, conditional_skip). ``test.skipIf(cond)`` is a *conditional*
    skip; ``runIf`` / ``each`` are plain tests.
    """
    func = node.child_by_field_name("function")
    if func is None or func.type != "call_expression":
        return _callee_name(node), False
    inner = _callee_name(func)
    root, _, prop = inner.rpartition(".")
    if prop not in _CURRIED or not root:
        return "", False
    if prop == "skipIf":
        return f"{root}.skip", True
    return root, False


def _test_call_kind(callee: str) -> str | None:
    """Return 'test', 'skip', 'todo', 'only', or None."""
    if callee in _TEST_CALLEES:
        if callee in {"xit", "xtest"}:
            return "skip"
        return "test"
    # test.skip / it.only / test.todo
    if "." not in callee:
        return None
    root, _, prop = callee.partition(".")
    if root not in {"test", "it"}:
        # describe.skip handled elsewhere
        return None
    if prop in {"skip", "skipIf"}:
        return "skip"
    if prop == "todo":
        return "todo"
    if prop == "only":
        return "only"
    if prop in {"each", "concurrent", "failing"}:
        return "test"
    return None


def _collect_from_body(
    body: Node,
    source: str,
    assertions: list[Assertion],
    skips: list[SkipMarker],
    handlers: list[ExceptionHandler],
    mocks: list[MockTarget],
    helpers: frozenset[str] = frozenset(),
) -> None:
    stack = [body]
    while stack:
        node = stack.pop()
        if node.type == "call_expression":
            callee = _callee_name(node)
            if _is_expect_matcher_call(node):
                assertion = _expect_assertion(node, source)
                if assertion:
                    assertions.append(assertion)
            elif callee in helpers:
                assertions.append(
                    Assertion(
                        kind="helper",
                        line=node.start_point[0] + 1,
                        text=_node_text(node, source).strip(),
                    )
                )
            elif callee == "assert" or callee.startswith("assert."):
                assertions.append(
                    Assertion(
                        kind="call",
                        line=node.start_point[0] + 1,
                        text=_node_text(node, source).strip(),
                    )
                )
            if callee in {"jest.mock", "vi.mock", "jest.doMock", "vi.doMock"}:
                target = _first_string_arg(node, source)
                if target:
                    mocks.append(
                        MockTarget(line=node.start_point[0] + 1, target=target.strip("'\""))
                    )
            elif callee in {"jest.spyOn", "vi.spyOn"}:
                target = _spy_target(node, source)
                if target:
                    mocks.append(MockTarget(line=node.start_point[0] + 1, target=target))
        if node.type == "try_statement":
            try_block = node.child_by_field_name("body")
            expects_raise = try_block is not None and _ends_with_failure(try_block, source)
            for child in node.children:
                if child.type == "catch_clause":
                    catch_body = None
                    for c in child.children:
                        if c.type == "statement_block":
                            catch_body = c
                    silenced = _is_silenced_js_block(catch_body, source) if catch_body else True
                    silenced = silenced and not expects_raise
                    handlers.append(
                        ExceptionHandler(
                            line=child.start_point[0] + 1,
                            silenced=silenced,
                            catches_broad=True,
                        )
                    )
        stack.extend(reversed(node.children))


def _is_expect_matcher_call(node: Node) -> bool:
    """True for ``expect(x).toBe(1)``, ``expect(x).not.toBe(1)``,
    ``expect(p).rejects.toThrow()`` and chai-style ``expect(x).to.equal(1)``."""
    return _expect_call(node) is not None


def _expect_call(node: Node) -> tuple[Node, list[str]] | None:
    """Return (``expect(...)`` call node, modifiers) for a matcher call."""
    if node.type != "call_expression":
        return None
    func = node.child_by_field_name("function")
    if func is None or func.type != "member_expression":
        return None
    modifiers: list[str] = []
    obj = func.child_by_field_name("object")
    while obj is not None and obj.type == "member_expression":
        prop = obj.child_by_field_name("property")
        name = prop.text.decode("utf-8") if prop is not None and prop.text else ""
        if name not in _EXPECT_MODIFIERS:
            return None
        modifiers.append(name)
        obj = obj.child_by_field_name("object")
    if obj is None or obj.type != "call_expression":
        return None
    name = _callee_name(obj)
    if name == "expect" or name.endswith(".expect"):
        return obj, modifiers
    return None


def _expect_assertion(node: Node, source: str) -> Assertion | None:
    """Parse expect(...).matcher(...) into an Assertion."""
    text = _node_text(node, source).strip()
    line = node.start_point[0] + 1
    matcher = _matcher_name(node)
    if matcher is None:
        return None
    found = _expect_call(node)
    negated = bool(found and "not" in found[1])
    expected = _matcher_expected(node, source)
    if negated:
        trivial = matcher in _TRIVIAL_NEGATED
        expected = f"not {expected}" if expected is not None else None
    else:
        trivial = matcher in _TRIVIAL_MATCHERS or _is_tautology(node, found, source)
    func = node.child_by_field_name("function")
    head = _node_text(func, source).strip() if func is not None else text
    return Assertion(
        kind="expect",
        line=line,
        text=text,
        expected=expected,
        trivial=trivial,
        head=re.sub(r"\s*\.\s*", ".", " ".join(head.split())),
        subject=_expect_subject(found, source),
    )


def _matcher_name(node: Node) -> str | None:
    # expect(x).toBe(1) → call(member(call(expect), toBe), args)
    if node.type != "call_expression":
        return None
    func = node.child_by_field_name("function")
    if func is None:
        return None
    if func.type == "member_expression":
        prop = func.child_by_field_name("property")
        if prop is not None and prop.text is not None:
            return prop.text.decode("utf-8")
    return None


def _expect_subject(found: tuple[Node, list[str]] | None, source: str) -> str:
    if found is None:
        return ""
    args = found[0].child_by_field_name("arguments")
    if args is None or not args.named_children:
        return ""
    return " ".join(_node_text(args.named_children[0], source).split())


def _is_tautology(node: Node, found: tuple[Node, list[str]] | None, source: str) -> bool:
    """``expect(x).toBe(x)`` / ``toEqual(x)`` compare a value with itself."""
    if found is None:
        return False
    subject_args = found[0].child_by_field_name("arguments")
    matcher_args = node.child_by_field_name("arguments")
    if subject_args is None or matcher_args is None:
        return False
    if not subject_args.named_children or not matcher_args.named_children:
        return False
    return _node_text(subject_args.named_children[0], source) == _node_text(
        matcher_args.named_children[0], source
    )


def _spy_target(node: Node, source: str) -> str | None:
    args = node.child_by_field_name("arguments")
    if args is None or len(args.named_children) < 2:
        return None
    obj, method = args.named_children[0], args.named_children[1]
    if method.type != "string":
        return None
    return f"{_node_text(obj, source)}.{_node_text(method, source).strip(chr(39) + chr(34))}"


def _ends_with_failure(block: Node, source: str) -> bool:
    """``try { f(); throw ... }`` / ``fail(...)`` idiom for expected errors."""
    statements = [c for c in block.named_children if c.type != "comment"]
    if not statements:
        return False
    last = statements[-1]
    if last.type == "throw_statement":
        return True
    text = _node_text(last, source).strip()
    return text.startswith(("fail(", "expect.fail(", "assert.fail("))


def _matcher_expected(node: Node, source: str) -> str | None:
    matcher = _matcher_name(node)
    if matcher in _NO_ARG_MATCHERS or matcher is None:
        return None
    if matcher not in _VALUE_MATCHERS:
        return None
    args = node.child_by_field_name("arguments")
    if args is None or not args.named_children:
        return None
    return _node_text(args.named_children[0], source).strip()


def _is_silenced_js_block(block: Node, source: str) -> bool:
    statements = [c for c in block.named_children if c.type != "comment"]
    if not statements:
        return True
    if len(statements) == 1:
        text = _node_text(statements[0], source).strip()
        if text in {"", ";", "{}"}:
            return True
        if text.startswith("return") and (
            text in {"return;", "return"} or text.startswith("return undefined")
        ):
            return True
    return False


def _collect_module_mocks(root: Node, source: str) -> list[MockTarget]:
    """jest.mock / vi.mock at module scope (hoisted by Jest/Vitest)."""
    mocks: list[MockTarget] = []
    for node in root.children:
        if node.type != "expression_statement":
            continue
        for child in node.children:
            if child.type != "call_expression":
                continue
            callee = _callee_name(child)
            if callee in {"jest.spyOn", "vi.spyOn"}:
                spy = _spy_target(child, source)
                if spy:
                    mocks.append(MockTarget(line=child.start_point[0] + 1, target=spy))
                continue
            if callee in {"jest.mock", "vi.mock", "jest.doMock", "vi.doMock"}:
                target = _first_string_arg(child, source)
                if target:
                    mocks.append(
                        MockTarget(
                            line=child.start_point[0] + 1,
                            target=target.strip("'\""),
                        )
                    )
    return mocks


def _collect_imports(root: Node, source: str) -> list[str]:
    modules: list[str] = []
    stack = [root]
    while stack:
        node = stack.pop()
        if node.type == "import_statement":
            for child in node.children:
                if child.type == "string":
                    raw = _node_text(child, source).strip("'\"")
                    modules.append(raw)
                    # also bare name without ./
                    leaf = raw.rsplit("/", 1)[-1]
                    if leaf and leaf not in modules:
                        modules.append(leaf)
        if node.type == "call_expression" and _callee_name(node) == "require":
            arg = _first_string_arg(node, source)
            if arg:
                raw = arg.strip("'\"")
                modules.append(raw)
        stack.extend(node.children)
    return modules


def _assertion_helpers(root: Node, source: str) -> frozenset[str]:
    """Top-level functions in the file whose body contains expect()/assert calls."""
    names: set[str] = set()
    for node in root.children:
        target = node.child_by_field_name("declaration") if node.type == "export_statement" else node
        if target is None:
            continue
        candidates: list[tuple[str, Node]] = []
        if target.type in {"function_declaration", "generator_function_declaration"}:
            name = target.child_by_field_name("name")
            body = target.child_by_field_name("body")
            if name is not None and body is not None:
                candidates.append((_node_text(name, source), body))
        elif target.type in {"lexical_declaration", "variable_declaration"}:
            for decl in target.named_children:
                if decl.type != "variable_declarator":
                    continue
                name = decl.child_by_field_name("name")
                value = decl.child_by_field_name("value")
                if name is None or value is None:
                    continue
                if value.type in {"arrow_function", "function_expression", "function"}:
                    body = value.child_by_field_name("body")
                    if body is not None:
                        candidates.append((_node_text(name, source), body))
        for name, body in candidates:
            if _contains_assertion(body):
                names.add(name)
    return frozenset(names)


def _contains_assertion(node: Node) -> bool:
    stack = [node]
    while stack:
        cur = stack.pop()
        if cur.type == "call_expression":
            if _is_expect_matcher_call(cur):
                return True
            name = _callee_name(cur)
            if name == "assert" or name.startswith("assert."):
                return True
        stack.extend(cur.children)
    return False


def _collect_aliases(root: Node, source: str) -> list[tuple[str, str]]:
    """Map local names to their import origin (``./pricing`` / ``./pricing.total``)."""
    aliases: list[tuple[str, str]] = []
    for node in root.children:
        if node.type != "import_statement":
            continue
        module = None
        clause = None
        for child in node.children:
            if child.type == "string":
                module = _node_text(child, source).strip("'\"")
            elif child.type == "import_clause":
                clause = child
        if module is None or clause is None:
            continue
        for part in clause.named_children:
            if part.type == "identifier":
                aliases.append((_node_text(part, source), module))
            elif part.type == "namespace_import":
                for ident in part.named_children:
                    if ident.type == "identifier":
                        aliases.append((_node_text(ident, source), module))
            elif part.type == "named_imports":
                for spec in part.named_children:
                    if spec.type != "import_specifier":
                        continue
                    name = spec.child_by_field_name("name")
                    alias = spec.child_by_field_name("alias") or name
                    if name is not None and alias is not None:
                        aliases.append(
                            (_node_text(alias, source), f"{module}.{_node_text(name, source)}")
                        )
    return aliases


def _callee_name(node: Node) -> str:
    func = node.child_by_field_name("function")
    if func is None:
        return ""
    return _expr_name(func)


def _expr_name(node: Node) -> str:
    if node.type == "identifier":
        return node.text.decode("utf-8")  # type: ignore[union-attr]
    if node.type == "member_expression":
        obj = node.child_by_field_name("object")
        prop = node.child_by_field_name("property")
        if obj is None or prop is None:
            return ""
        return f"{_expr_name(obj)}.{prop.text.decode('utf-8')}"  # type: ignore[union-attr]
    return ""


def _first_string_arg(node: Node, source: str) -> str | None:
    args = node.child_by_field_name("arguments")
    if args is None:
        return None
    for child in args.named_children:
        if child.type == "string":
            return _node_text(child, source).strip("'\"")
        if child.type == "template_string":
            return _node_text(child, source).strip("`")
    return None


def _callback_body(node: Node) -> Node | None:
    args = node.child_by_field_name("arguments")
    if args is None:
        return None
    for child in args.named_children:
        if child.type in {"arrow_function", "function_expression", "function"}:
            body = child.child_by_field_name("body")
            if body is None:
                return None
            if body.type == "statement_block":
                return body
            return body
    return None


def _node_text(node: Node, source: str) -> str:
    if node.text is not None:
        return node.text.decode("utf-8")
    return source.encode("utf-8")[node.start_byte : node.end_byte].decode("utf-8")
