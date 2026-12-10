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


@dataclass(frozen=True)
class SkipMarker:
    """A skip / xfail / skipif marker attached to a test."""

    kind: str  # "skip" | "xfail" | "skipif"
    line: int
    unconditional: bool  # True for skip, xfail, or skipif(True)


@dataclass(frozen=True)
class TestCase:
    """One test function or method."""

    qualname: str  # e.g. "test_foo" or "TestFoo.test_bar"
    name: str
    line: int
    assertions: tuple[Assertion, ...] = ()
    skips: tuple[SkipMarker, ...] = ()


@dataclass(frozen=True)
class TestFile:
    """Parsed representation of a test file."""

    path: str
    tests: tuple[TestCase, ...] = ()
    source: str = ""


@dataclass(frozen=True)
class DiffPair:
    """Before/after contents of a changed file."""

    path: str
    before: str | None  # None if file is new
    after: str | None  # None if file was deleted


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

    @property
    def errors(self) -> int:
        return sum(1 for f in self.findings if f.severity == "error")

    @property
    def warnings(self) -> int:
        return sum(1 for f in self.findings if f.severity == "warning")
