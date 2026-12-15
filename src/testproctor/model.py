"""Common model for parsed tests and findings (language-agnostic)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Severity = Literal["error", "warning"]


@dataclass(frozen=True)
class Assertion:
    """A single assertion or assertion-like construct in a test."""

    kind: str  # "assert" | "raises" | "warns" | "other"
    line: int
    text: str
    expected: str | None = None  # RHS / expected side when comparable
    trivial: bool = False
    # what is being checked, without the expected value:
    # "assert total(100) ==", "expect(fn).toHaveBeenCalledWith", "self.assertEqual(total(1)"
    head: str = ""
    # the value under test: "total(100)", "wrapper.vm.alert", "result"
    subject: str = ""


@dataclass(frozen=True)
class SkipMarker:
    """A skip / xfail / skipif marker attached to a test."""

    kind: str  # "skip" | "xfail" | "skipif"
    line: int
    unconditional: bool  # True for skip, xfail, or skipif(True)


@dataclass(frozen=True)
class ExceptionHandler:
    """A try/except that may swallow errors inside a test."""

    line: int
    silenced: bool  # body is pass / ellipsis / bare return
    catches_broad: bool  # Exception or BaseException or bare except


@dataclass(frozen=True)
class MockTarget:
    """A mock/patch of some target string (module path or name)."""

    line: int
    target: str


@dataclass(frozen=True)
class TestCase:
    """One test function or method."""

    qualname: str  # e.g. "test_foo" or "TestFoo.test_bar"
    name: str
    line: int
    assertions: tuple[Assertion, ...] = ()
    skips: tuple[SkipMarker, ...] = ()
    exception_handlers: tuple[ExceptionHandler, ...] = ()
    mocks: tuple[MockTarget, ...] = ()
    imported_modules: tuple[str, ...] = ()
    # rows of a data table driving the test (@pytest.mark.parametrize / it.each),
    # each row as its normalised elements; empty when the test has no literal table
    cases: tuple[tuple[str, ...], ...] = ()


@dataclass(frozen=True)
class TestFile:
    """Parsed representation of a test file."""

    path: str
    tests: tuple[TestCase, ...] = ()
    source: str = ""
    imported_modules: tuple[str, ...] = ()
    # local name -> qualified origin, e.g. ("discount", "pricing.discount"),
    # ("pricing", "pricing") or for JS ("total", "./pricing.total")
    import_aliases: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class DiffPair:
    """Before/after contents of a changed file."""

    path: str
    before: str | None  # None if file is new
    after: str | None  # None if file was deleted


@dataclass(frozen=True)
class RuleContext:
    """Cross-file context for rules that need the whole diff."""

    production_code_changed: bool = False
    changed_paths: tuple[str, ...] = ()
    deleted_paths: tuple[str, ...] = ()
    # tests that appear in this change set but did not exist before, across all files
    # (lets TT002 recognise a test that was moved to another module)
    added_tests: tuple[TestCase, ...] = ()


@dataclass(frozen=True)
class Finding:
    """A rule violation reported to the user."""

    rule: str
    severity: Severity
    file: str
    line: int
    message: str
    detail: str = ""


@dataclass
class CheckResult:
    """Aggregate result of a check run."""

    findings: list[Finding] = field(default_factory=list)
    files_checked: int = 0
    fail_on: str = "error"  # error | warning | never

    @property
    def errors(self) -> int:
        return sum(1 for f in self.findings if f.severity == "error")

    @property
    def warnings(self) -> int:
        return sum(1 for f in self.findings if f.severity == "warning")

    @property
    def failed(self) -> bool:
        if self.fail_on == "never":
            return False
        if self.fail_on == "warning":
            return bool(self.findings)
        return bool(self.errors)
