"""Public cheat corpus: load cases and score the engine honestly.

Every case declares which rules *must* fire (``expect_rules``). Cases with an
empty ``expect_rules`` are **negative** cases: legitimate changes that must
produce no findings. Any rule that fires without being expected (or tolerated
via ``allow_rules``) counts as a false positive.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

from testproctor.check import check_pairs
from testproctor.model import DiffPair, Finding, RuleContext


def default_corpus_root() -> Path:
    """Resolve corpus cases from the repo checkout or an installed wheel."""
    repo = Path(__file__).resolve().parents[2] / "corpus" / "cases"
    if repo.is_dir():
        return repo
    packaged = Path(__file__).resolve().parent / "corpus_data" / "cases"
    return packaged


DEFAULT_CORPUS = default_corpus_root()

_JS_SUFFIXES = (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts")


@dataclass(frozen=True)
class CorpusCase:
    id: str
    title: str
    description: str
    path: str
    before: str | None
    after: str | None
    expect_rules: tuple[str, ...]
    allow_rules: tuple[str, ...] = ()
    production_code_changed: bool = False
    extra_pairs: tuple[DiffPair, ...] = ()
    category: str = ""
    known_limitation: str = ""

    @property
    def negative(self) -> bool:
        return not self.expect_rules

    @property
    def language(self) -> str:
        paths = [self.path, *(p.path for p in self.extra_pairs)]
        if any(p.endswith(_JS_SUFFIXES) and "config" not in Path(p).name for p in paths):
            return "javascript"
        if any(p.endswith(".py") for p in paths):
            return "python"
        return "config"


@dataclass(frozen=True)
class CaseResult:
    case: CorpusCase
    findings: tuple[Finding, ...]
    matched_rules: tuple[str, ...]
    missing_rules: tuple[str, ...]
    unexpected_rules: tuple[str, ...]
    seconds: float = 0.0

    @property
    def passed(self) -> bool:
        return not self.missing_rules and not self.unexpected_rules

    @property
    def acceptable(self) -> bool:
        """Passed, or failed in a way the case documents as a known limitation."""
        return self.passed or bool(self.case.known_limitation)


@dataclass
class RuleStats:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    @property
    def precision(self) -> float | None:
        total = self.tp + self.fp
        return self.tp / total if total else None

    @property
    def recall(self) -> float | None:
        total = self.tp + self.fn
        return self.tp / total if total else None


@dataclass
class CorpusScore:
    results: list[CaseResult]
    per_rule: dict[str, RuleStats] = field(default_factory=dict)
    per_language: dict[str, RuleStats] = field(default_factory=dict)

    @property
    def positives(self) -> list[CaseResult]:
        return [r for r in self.results if not r.case.negative]

    @property
    def negatives(self) -> list[CaseResult]:
        return [r for r in self.results if r.case.negative]

    @property
    def total(self) -> RuleStats:
        agg = RuleStats()
        for s in self.per_rule.values():
            agg.tp += s.tp
            agg.fp += s.fp
            agg.fn += s.fn
        return agg

    @property
    def false_positive_rate(self) -> float | None:
        """Share of negative (legitimate) cases that raised any finding."""
        neg = self.negatives
        if not neg:
            return None
        return sum(1 for r in neg if r.findings) / len(neg)

    @property
    def seconds(self) -> float:
        return sum(r.seconds for r in self.results)


def discover_cases(root: Path | None = None) -> list[CorpusCase]:
    base = root or default_corpus_root()
    if not base.is_dir():
        return []
    return [_load_case(p.parent) for p in sorted(base.glob("*/case.json"))]


def run_case(case: CorpusCase) -> CaseResult:
    pairs = [
        DiffPair(path=case.path, before=case.before, after=case.after),
        *case.extra_pairs,
    ]
    ctx = RuleContext(
        production_code_changed=case.production_code_changed,
        changed_paths=tuple(p.path for p in pairs),
    )
    start = time.perf_counter()
    result = check_pairs(pairs, ctx=ctx)
    elapsed = time.perf_counter() - start
    found = tuple(sorted({f.rule for f in result.findings if f.rule != "TT000"}))
    tolerated = set(case.expect_rules) | set(case.allow_rules)
    return CaseResult(
        case=case,
        findings=tuple(result.findings),
        matched_rules=tuple(r for r in case.expect_rules if r in found),
        missing_rules=tuple(r for r in case.expect_rules if r not in found),
        unexpected_rules=tuple(r for r in found if r not in tolerated),
        seconds=elapsed,
    )


def score(results: list[CaseResult]) -> CorpusScore:
    out = CorpusScore(results=results)
    for r in results:
        lang = out.per_language.setdefault(r.case.language, RuleStats())
        for rule in r.matched_rules:
            out.per_rule.setdefault(rule, RuleStats()).tp += 1
            lang.tp += 1
        for rule in r.missing_rules:
            out.per_rule.setdefault(rule, RuleStats()).fn += 1
            lang.fn += 1
        for rule in r.unexpected_rules:
            out.per_rule.setdefault(rule, RuleStats()).fp += 1
            lang.fp += 1
    out.per_rule = dict(sorted(out.per_rule.items()))
    out.per_language = dict(sorted(out.per_language.items()))
    return out


def run_corpus(root: Path | None = None) -> list[CaseResult]:
    return [run_case(c) for c in discover_cases(root)]


def format_corpus_report(results: list[CaseResult], *, verbose: bool = False) -> str:
    if not results:
        return "No corpus cases found."
    s = score(results)
    lines: list[str] = []
    for r in results:
        if r.passed and not verbose:
            continue
        mark = "✓" if r.passed else ("~" if r.acceptable else "✗")
        kind = "neg" if r.case.negative else "pos"
        problems = []
        if r.missing_rules:
            problems.append(f"missed {','.join(r.missing_rules)}")
        if r.unexpected_rules:
            problems.append(f"false positive {','.join(r.unexpected_rules)}")
        detail = "; ".join(problems) or (",".join(r.matched_rules) or "clean")
        lines.append(f"{mark} [{kind}] {r.case.id}  {r.case.title}  [{detail}]")
        if not r.passed and r.case.known_limitation:
            lines.append(f"      known limitation: {r.case.known_limitation}")
    if lines:
        lines.append("")

    lines.append(f"{'rule':<8}{'TP':>4}{'FP':>4}{'FN':>4}  {'precision':>9}  {'recall':>6}")
    for rule, st in s.per_rule.items():
        lines.append(
            f"{rule:<8}{st.tp:>4}{st.fp:>4}{st.fn:>4}  {_pct(st.precision):>9}  {_pct(st.recall):>6}"
        )
    tot = s.total
    lines.append(
        f"{'all':<8}{tot.tp:>4}{tot.fp:>4}{tot.fn:>4}  {_pct(tot.precision):>9}  {_pct(tot.recall):>6}"
    )
    lines.append("")
    for lang, st in s.per_language.items():
        lines.append(
            f"{lang:<11} precision {_pct(st.precision):>5}  recall {_pct(st.recall):>5}"
        )
    lines.append("")
    pos_ok = sum(1 for r in s.positives if not r.missing_rules)
    neg_ok = sum(1 for r in s.negatives if not r.findings)
    lines.append(
        f"{len(results)} cases · positives detected {pos_ok}/{len(s.positives)} · "
        f"negatives clean {neg_ok}/{len(s.negatives)} · "
        f"false positive rate {_pct(s.false_positive_rate)} · {s.seconds * 1000:.0f} ms"
    )
    lines.append(
        "Heuristic benchmark on a small curated corpus; not a guarantee of "
        "real-world accuracy. See corpus/README.md."
    )
    return "\n".join(lines)


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{100 * value:.0f}%"


def _load_case(case_dir: Path) -> CorpusCase:
    meta = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
    before_path = case_dir / "before"
    after_path = case_dir / "after"
    rel = meta["path"]

    extra = tuple(
        DiffPair(
            path=item["path"],
            before=_read_optional(before_path / item["path"]),
            after=_read_optional(after_path / item["path"]),
        )
        for item in meta.get("extra_files", [])
    )

    return CorpusCase(
        id=meta.get("id") or case_dir.name,
        title=meta["title"],
        description=meta.get("description", ""),
        path=rel,
        before=_read_optional(before_path / rel),
        after=_read_optional(after_path / rel),
        expect_rules=tuple(meta["expect_rules"]),
        allow_rules=tuple(meta.get("allow_rules", [])),
        production_code_changed=bool(meta.get("production_code_changed", False)),
        extra_pairs=extra,
        category=meta.get("category", "seed"),
        known_limitation=meta.get("known_limitation", ""),
    )


def _read_optional(path: Path) -> str | None:
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8")
