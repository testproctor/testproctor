"""Collect changed test files and their before/after contents from git."""

from __future__ import annotations

import subprocess
from pathlib import Path

from testproctor.model import DiffPair


class CollectError(Exception):
    """Git or filesystem error while collecting diffs."""


def is_pytest_file(path: str) -> bool:
    """Return True if path looks like a pytest test module."""
    name = Path(path).name
    if not name.endswith(".py"):
        return False
    return name.startswith("test_") or name.endswith("_test.py")


def collect_diff_pairs(
    *,
    cwd: Path | None = None,
    base: str | None = None,
    staged: bool = False,
) -> list[DiffPair]:
    """Return DiffPairs for changed pytest files.

    Default: if there are staged changes, compare index vs HEAD; otherwise
    working tree vs HEAD. With ``base``, compare working tree (or staged with
    ``staged=True``) against that ref.

    Repositories with no commits yet are supported: every pytest file in the
    working tree (or index) is treated as new (``before=None``).
    """
    root = cwd or Path.cwd()
    _ensure_git_repo(root)

    if base is not None and not _ref_exists(root, base):
        raise CollectError(f"unknown git ref: {base}")

    if base is None and not _has_head(root):
        return _pairs_unborn(root, staged=staged)

    if base is not None:
        paths = _changed_paths(root, base=base, staged=staged)
        before_ref = base
        use_staged_after = staged
    elif staged or _has_staged_changes(root):
        paths = _changed_paths(root, base="HEAD", staged=True)
        before_ref = "HEAD"
        use_staged_after = True
    else:
        paths = _changed_paths(root, base="HEAD", staged=False)
        before_ref = "HEAD"
        use_staged_after = False

    return _build_pairs(root, paths, before_ref=before_ref, use_staged_after=use_staged_after)


def _pairs_unborn(root: Path, *, staged: bool) -> list[DiffPair]:
    """Collect pairs when the repo has no commits (unborn HEAD)."""
    if staged:
        paths = _run(
            root, ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"]
        ).splitlines()
        return _build_pairs(root, paths, before_ref=None, use_staged_after=True)
    # All staged + untracked + tracked-in-index files visible in the tree
    staged_paths = _run(
        root, ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"]
    ).splitlines()
    untracked = _run(
        root, ["git", "ls-files", "--others", "--exclude-standard"]
    ).splitlines()
    # Also include already-staged paths listed via ls-files
    cached = _run(root, ["git", "ls-files", "--cached"]).splitlines()
    paths = list(dict.fromkeys([*staged_paths, *cached, *untracked]))
    return _build_pairs(root, paths, before_ref=None, use_staged_after=False)


def _build_pairs(
    root: Path,
    paths: list[str],
    *,
    before_ref: str | None,
    use_staged_after: bool,
) -> list[DiffPair]:
    pairs: list[DiffPair] = []
    for path in paths:
        path = path.strip()
        if not path or not is_pytest_file(path):
            continue
        before = _git_show(root, before_ref, path) if before_ref is not None else None
        if use_staged_after:
            after = _git_show(root, "", path)
            if after is None:
                after = _read_working_tree(root, path)
        else:
            after = _read_working_tree(root, path)
        if before is None and after is None:
            continue
        pairs.append(DiffPair(path=path, before=before, after=after))
    return pairs


def _ensure_git_repo(root: Path) -> None:
    try:
        _run(root, ["git", "rev-parse", "--is-inside-work-tree"])
    except CollectError as exc:
        raise CollectError(f"not a git repository: {root}") from exc


def _has_head(root: Path) -> bool:
    return _ref_exists(root, "HEAD")


def _ref_exists(root: Path, ref: str) -> bool:
    proc = subprocess.run(
        ["git", "rev-parse", "--verify", f"{ref}^{{commit}}"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode == 0


def _has_staged_changes(root: Path) -> bool:
    out = _run(root, ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMRD"])
    return bool(out.strip())


def _changed_paths(root: Path, *, base: str, staged: bool) -> list[str]:
    if staged:
        cmd = ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMRD", base]
    else:
        cmd = ["git", "diff", "--name-only", "--diff-filter=ACMRD", base]
    names = _run(root, cmd).splitlines()
    if not staged:
        untracked = _run(
            root,
            ["git", "ls-files", "--others", "--exclude-standard"],
        ).splitlines()
        names = list(dict.fromkeys([*names, *untracked]))
    return [n for n in names if n.strip()]


def _git_show(root: Path, ref: str, path: str) -> str | None:
    """Show file contents at ref:path. ref='' means staged index (:path)."""
    spec = f":{path}" if ref == "" else f"{ref}:{path}"
    try:
        return _run(root, ["git", "show", spec], check=True)
    except CollectError:
        return None


def _read_working_tree(root: Path, path: str) -> str | None:
    file_path = root / path
    if not file_path.is_file():
        return None
    try:
        return file_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise CollectError(f"cannot read {path}: {exc}") from exc


def _run(root: Path, cmd: list[str], *, check: bool = True) -> str:
    try:
        proc = subprocess.run(
            cmd,
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError as exc:
        raise CollectError("git is not installed or not on PATH") from exc
    if check and proc.returncode != 0:
        msg = (proc.stderr or proc.stdout or "").strip() or f"command failed: {' '.join(cmd)}"
        raise CollectError(msg)
    return proc.stdout
