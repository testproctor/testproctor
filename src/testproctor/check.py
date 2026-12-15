"""Orchestrate collect → parse → rules → suppress."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from testproctor.collect import (
    CollectError,
    branch_changed_paths,
    collect,
    is_production_path,
)
from testproctor.config import Config, ConfigError, load_config
from testproctor.model import CheckResult, DiffPair, RuleContext
from testproctor.report.text import sort_findings
from testproctor.rules import parse_pair, run_rules
from testproctor.suppress import apply_suppressions


def check_pairs(
    pairs: list[DiffPair],
    *,
    ctx: RuleContext | None = None,
    config: Config | None = None,
) -> CheckResult:
    """Run rules on pre-collected DiffPairs (useful for tests)."""
    context = ctx or RuleContext(
        production_code_changed=False,
        changed_paths=tuple(p.path for p in pairs),
    )
    pairs = _pair_moved_files(pairs)
    parsed = [parse_pair(pair) for pair in pairs]
    added = []
    for before, after in parsed:
        existing = {t.qualname for t in before.tests}
        added.extend(t for t in after.tests if t.qualname not in existing)
    deleted = set(context.deleted_paths) | {p.path for p in pairs if p.after is None}
    context = replace(
        context, added_tests=tuple(added), deleted_paths=tuple(sorted(deleted))
    )
    findings = []
    for pair, sides in zip(pairs, parsed):
        file_findings = run_rules(pair, ctx=context, parsed=sides)
        source = pair.after if pair.after is not None else pair.before or ""
        file_findings = apply_suppressions(
            source, pair.path, file_findings, before_source=pair.before
        )
        findings.extend(file_findings)
    cfg = config or Config()
    return CheckResult(
        findings=sort_findings(cfg.apply(findings)),
        files_checked=len(pairs),
        fail_on=cfg.fail_on,
    )


def _pair_moved_files(pairs: list[DiffPair]) -> list[DiffPair]:
    """Treat a deleted file + an added file with the same name as one moved file.

    Covers diffs where git rename detection was off or failed; the moved file is
    then compared against its old contents instead of looking brand new.
    """
    deleted = {}
    for p in pairs:
        if p.after is None and p.before is not None:
            deleted.setdefault(Path(p.path).name, []).append(p)
    if not deleted:
        return pairs
    out: list[DiffPair] = []
    consumed: set[str] = set()
    for p in pairs:
        if p.before is None and p.after is not None:
            candidates = [d for d in deleted.get(Path(p.path).name, []) if d.path not in consumed]
            match = _best_match(p, candidates)
            if match is not None:
                consumed.add(match.path)
                out.append(DiffPair(path=p.path, before=match.before, after=p.after))
                continue
        out.append(p)
    return [p for p in out if p.path not in consumed]


def _best_match(added: DiffPair, candidates: list[DiffPair]) -> DiffPair | None:
    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0]
    # several files share the name (e.g. many test.ts): pick the closest parent dirs
    def score(c: DiffPair) -> int:
        a = Path(added.path).parent.parts[::-1]
        b = Path(c.path).parent.parts[::-1]
        n = 0
        for x, y in zip(a, b):
            if x != y:
                break
            n += 1
        return n

    best = max(candidates, key=score)
    return best if score(best) > 0 else None


def run_check(
    *,
    cwd: Path | None = None,
    base: str | None = None,
    staged: bool = False,
    config: Config | None = None,
) -> CheckResult:
    """Collect git diffs and run the rule engine (config from the repo if not given)."""
    result = collect(cwd=cwd, base=base, staged=staged)
    cfg = config if config is not None else load_config(repo_root(cwd))
    production_changed = result.production_code_changed
    if base is None and not production_changed:
        # Working-tree / staged checks (agent hooks, pre-commit) only see uncommitted
        # changes. A production change committed earlier on this branch still matters
        # when an agent then edits expected values: include it as context.
        root = repo_root(cwd)
        production_changed = any(
            is_production_path(p) for p in branch_changed_paths(root, cfg.base_branch)
        )
    ctx = RuleContext(
        production_code_changed=production_changed,
        changed_paths=result.all_changed_paths,
        deleted_paths=result.deleted_paths,
    )
    return check_pairs(result.pairs, ctx=ctx, config=cfg)


def repo_root(cwd: Path | None) -> Path:
    import subprocess

    base = cwd or Path.cwd()
    proc = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=base,
        capture_output=True,
        text=True,
        check=False,
    )
    return Path(proc.stdout.strip()) if proc.returncode == 0 else base


__all__ = ["CollectError", "ConfigError", "check_pairs", "run_check"]
