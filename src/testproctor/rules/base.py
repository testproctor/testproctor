"""Base types for testproctor rules."""

from __future__ import annotations

from abc import ABC, abstractmethod

from testproctor.model import Finding, RuleContext, TestFile


class Rule(ABC):
    """A single TT0xx detection rule."""

    id: str
    severity: str = "error"

    @abstractmethod
    def check(
        self,
        before: TestFile,
        after: TestFile,
        ctx: RuleContext | None = None,
    ) -> list[Finding]:
        """Compare before vs after and return findings."""
