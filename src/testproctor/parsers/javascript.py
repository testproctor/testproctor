"""Parse Jest / Vitest test modules with tree-sitter."""

from __future__ import annotations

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
_TRIVIAL_MATCHERS = frozenset(
    {
        "toBeDefined",
        "toBeUndefined",
        "toBeTruthy",
        "toBeFalsy",
        "toBeNull",
        "toBeNaN",
    }
)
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
    tests: list[TestCase] = []
    _walk_tests(
        root,
        source,
        tests,
        describe_stack=[],
        file_imports=imports,
        file_mocks=file_mocks,
    )
    return TestFile(path=path, tests=tuple(tests), source=source, imported_modules=imports)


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
) -> None:
    if node.type == "call_expression":
        callee = _callee_name(node)
        if callee in _DESCRIBE_CALLEES or callee.endswith(".describe"):
            title = _first_string_arg(node, source) or "describe"
            body = _callback_body(node)
            if body is not None:
                _walk_tests(
                    body,
                    source,
                    out,
                    describe_stack=[*describe_stack, title],
                    file_imports=file_imports,
                    file_mocks=file_mocks,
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
            if kind in {"skip", "todo", "only"}:
                skips.append(
                    SkipMarker(
                        kind="skip",
                        line=node.start_point[0] + 1,
                        unconditional=True,
                    )
                )
            if body is not None:
                _collect_from_body(body, source, assertions, skips, handlers, mocks)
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
        )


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
            if callee in {"jest.mock", "vi.mock", "jest.spyOn", "vi.spyOn"} or callee.endswith(
                ".mock"
            ):
                target = _first_string_arg(node, source)
                if target:
                    mocks.append(
                        MockTarget(line=node.start_point[0] + 1, target=target.strip("'\""))
                    )
        if node.type == "try_statement":
            for child in node.children:
                if child.type == "catch_clause":
                    catch_body = None
                    for c in child.children:
                        if c.type == "statement_block":
                            catch_body = c
                    silenced = _is_silenced_js_block(catch_body, source) if catch_body else True
                    handlers.append(
                        ExceptionHandler(
                            line=child.start_point[0] + 1,
                            silenced=silenced,
                            catches_broad=True,
                        )
                    )
        stack.extend(reversed(node.children))


def _is_expect_matcher_call(node: Node) -> bool:
    """True for ``expect(...).toBe(...)`` / ``expect(...).toBeDefined()`` shapes."""
    if node.type != "call_expression":
        return False
    func = node.child_by_field_name("function")
    if func is None or func.type != "member_expression":
        return False
    obj = func.child_by_field_name("object")
    if obj is None:
        return False
    if obj.type == "call_expression":
        name = _callee_name(obj)
        return name == "expect" or name.endswith(".expect")
    return False


def _expect_assertion(node: Node, source: str) -> Assertion | None:
    """Parse expect(...).matcher(...) into an Assertion."""
    text = _node_text(node, source).strip()
    line = node.start_point[0] + 1
    matcher = _matcher_name(node)
    expected = _matcher_expected(node, source)
    trivial = matcher in _TRIVIAL_MATCHERS if matcher else False
    if matcher is None:
        return None
    return Assertion(
        kind="expect",
        line=line,
        text=text,
        expected=expected,
        trivial=trivial,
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


def _matcher_expected(node: Node, source: str) -> str | None:
    matcher = _matcher_name(node)
    if matcher in _TRIVIAL_MATCHERS or matcher is None:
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
            if callee in {"jest.mock", "vi.mock", "jest.spyOn", "vi.spyOn"}:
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
