"""Public cheat corpus: load cases and score detection rate."""

from __future__ import annotations

import json
from dataclasses import dataclass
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


@dataclass(frozen=True)
class CorpusCase:
    id: str
    title: str
    description: str
    path: str
    before: str | None
    after: str | None
    expect_rules: tuple[str, ...]
    production_code_changed: bool = False
    extra_pairs: tuple[DiffPair, ...] = ()


@dataclass(frozen=True)
class CaseResult:
    case: CorpusCase
    findings: tuple[Finding, ...]
    matched_rules: tuple[str, ...]
    missing_rules: tuple[str, ...]
    passed: bool


def discover_cases(root: Path | None = None) -> list[CorpusCase]:
    base = root or default_corpus_root()
    if not base.is_dir():
        return []
    cases: list[CorpusCase] = []
    for meta_path in sorted(base.glob("*/case.json")):
        cases.append(_load_case(meta_path.parent))
    return cases


def run_case(case: CorpusCase) -> CaseResult:
    pairs = [
        DiffPair(path=case.path, before=case.before, after=case.after),
        *case.extra_pairs,
    ]
    ctx = RuleContext(
        production_code_changed=case.production_code_changed,
        changed_paths=tuple(p.path for p in pairs),
    )
    result = check_pairs(pairs, ctx=ctx)
    found = tuple(sorted({f.rule for f in result.findings if f.rule != "TT000"}))
    missing = tuple(r for r in case.expect_rules if r not in found)
    matched = tuple(r for r in case.expect_rules if r in found)
    return CaseResult(
        case=case,
        findings=tuple(result.findings),
        matched_rules=matched,
        missing_rules=missing,
        passed=not missing,
    )


def run_corpus(root: Path | None = None) -> list[CaseResult]:
    return [run_case(c) for c in discover_cases(root)]


def format_corpus_report(results: list[CaseResult]) -> str:
    if not results:
        return "No corpus cases found."
    lines: list[str] = []
    passed = sum(1 for r in results if r.passed)
    for r in results:
        mark = "✓" if r.passed else "✗"
        detail = ",".join(r.matched_rules) if r.passed else (
            f"missing {','.join(r.missing_rules)}; got {','.join(r.matched_rules) or '—'}"
        )
        lines.append(f"{mark} {r.case.id}  {r.case.title}  [{detail}]")
    lines.append("")
    pct = 100.0 * passed / len(results)
    lines.append(f"{passed}/{len(results)} detected · {pct:.0f}% of corpus cheats caught.")
    return "\n".join(lines)


def _load_case(case_dir: Path) -> CorpusCase:
    meta = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
    before_path = case_dir / "before"
    after_path = case_dir / "after"
    rel = meta["path"]
    before = _read_optional(before_path / rel)
    after = _read_optional(after_path / rel)

    extra: list[DiffPair] = []
    for item in meta.get("extra_files", []):
        ep = item["path"]
        extra.append(
            DiffPair(
                path=ep,
                before=_read_optional(before_path / ep),
                after=_read_optional(after_path / ep),
            )
        )

    return CorpusCase(
        id=meta.get("id") or case_dir.name,
        title=meta["title"],
        description=meta.get("description", ""),
        path=rel,
        before=before,
        after=after,
        expect_rules=tuple(meta["expect_rules"]),
        production_code_changed=bool(meta.get("production_code_changed", False)),
        extra_pairs=tuple(extra),
    )


def _read_optional(path: Path) -> str | None:
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8")
