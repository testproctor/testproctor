"""Collect changed test/config files and their before/after contents from git."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from testproctor.model import DiffPair

CONFIG_FILENAMES = frozenset(
    {
        "pytest.ini",
        "pyproject.toml",
        "setup.cfg",
        "tox.ini",
        ".coveragerc",
        "conftest.py",
        "package.json",
        "jest.config.js",
        "jest.config.cjs",
        "jest.config.mjs",
        "jest.config.ts",
        "vitest.config.js",
        "vitest.config.ts",
        "vitest.config.mjs",
    }
)

_JS_TEST_SUFFIXES = (
    ".test.js",
    ".test.jsx",
    ".test.mjs",
    ".test.cjs",
    ".test.ts",
    ".test.tsx",
    ".spec.js",
    ".spec.jsx",
    ".spec.mjs",
    ".spec.cjs",
    ".spec.ts",
    ".spec.tsx",
)


_JS_EXTENSIONS = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs")


class CollectError(Exception):
    """Git or filesystem error while collecting diffs."""


@dataclass(frozen=True)
class CollectResult:
    pairs: list[DiffPair]
    all_changed_paths: tuple[str, ...]
    deleted_paths: tuple[str, ...] = ()

    @property
    def production_code_changed(self) -> bool:
        return any(is_production_path(p) for p in self.all_changed_paths)


def unit_name(path: str) -> str:
    """Name of the unit a test file targets: ``tests/test_pricing.py`` → ``pricing``."""
    name = Path(path.replace("\\", "/")).name
    for suffix in (*_JS_TEST_SUFFIXES, ".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"):
        if name.endswith(suffix):
            name = name[: -len(suffix)]
            break
    if name.startswith("test_"):
        name = name[len("test_") :]
    elif name.endswith("_test"):
        name = name[: -len("_test")]
    return name


def is_corpus_path(path: str) -> bool:
    normalized = path.replace("\\", "/")
    return normalized == "corpus" or normalized.startswith("corpus/")


def is_pytest_file(path: str) -> bool:
    """Return True if path looks like a pytest test module."""
    if is_corpus_path(path):
        return False
    name = Path(path).name
    if not name.endswith(".py"):
        return False
    if name == "conftest.py":
        return False
    return name.startswith("test_") or name.endswith("_test.py")


def is_javascript_test_file(path: str) -> bool:
    """Return True if path looks like a Jest/Vitest test module."""
    if is_corpus_path(path):
        return False
    normalized = path.replace("\\", "/")
    name = Path(normalized).name
    lower = name.lower()
    if any(lower.endswith(suf) for suf in _JS_TEST_SUFFIXES):
        return True
    # src/addDays/test.ts (date-fns style colocated tests)
    if lower.rsplit(".", 1)[0] in {"test", "spec"} and lower.endswith(_JS_EXTENSIONS):
        return True
    # __tests__/foo.js (not itself ending in .test)
    parts = Path(normalized).parts
    if "__tests__" in parts and lower.endswith(_JS_EXTENSIONS):
        return True
    return False


def is_test_file(path: str) -> bool:
    return is_pytest_file(path) or is_javascript_test_file(path)


def is_config_file(path: str) -> bool:
    """Return True if path is runner/CI config we watch for TT009."""
    if is_corpus_path(path):
        return False
    name = Path(path).name
    if name in CONFIG_FILENAMES:
        return True
    # vitest.config.*.ts / jest.config.*
    if name.startswith("jest.config.") or name.startswith("vitest.config."):
        return True
    parts = Path(path).parts
    if ".github" in parts and "workflows" in parts:
        return name.endswith((".yml", ".yaml"))
    return False


def is_checkable_file(path: str) -> bool:
    return is_test_file(path) or is_config_file(path)


def is_production_path(path: str) -> bool:
    """Non-test source that indicates implementation changed."""
    if is_test_file(path) or is_config_file(path):
        return False
    lower = path.replace("\\", "/").lower()
    return lower.endswith((".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"))


def collect_diff_pairs(
    *,
    cwd: Path | None = None,
    base: str | None = None,
    staged: bool = False,
) -> list[DiffPair]:
    """Return DiffPairs for changed test/config files."""
    return collect(cwd=cwd, base=base, staged=staged).pairs


def collect(
    *,
    cwd: Path | None = None,
    base: str | None = None,
    staged: bool = False,
) -> CollectResult:
    """Collect checkable DiffPairs plus the full list of changed paths."""
    root = cwd or Path.cwd()
    _ensure_git_repo(root)

    if base is not None and not _ref_exists(root, base):
        raise CollectError(f"unknown git ref: {base}")

    if base is None and not _has_head(root):
        all_paths = _unborn_paths(root, staged=staged)
        pairs = _build_pairs(root, all_paths, before_ref=None, use_staged_after=staged)
        return CollectResult(pairs=pairs, all_changed_paths=tuple(all_paths))

    if base is not None:
        all_paths = _changed_paths(root, base=base, staged=staged)
        before_ref = base
        use_staged_after = staged
    elif staged or _has_staged_changes(root):
        all_paths = _changed_paths(root, base="HEAD", staged=True)
        before_ref = "HEAD"
        use_staged_after = True
    else:
        all_paths = _changed_paths(root, base="HEAD", staged=False)
        before_ref = "HEAD"
        use_staged_after = False

    renames = _renamed_paths(root, base=before_ref, staged=use_staged_after)
    pairs = _build_pairs(
        root,
        all_paths,
        before_ref=before_ref,
        use_staged_after=use_staged_after,
        renames=renames,
    )
    deleted_cmd = ["git", "diff", "--name-only", "--diff-filter=D"]
    if use_staged_after:
        deleted_cmd.insert(2, "--cached")
    deleted = tuple(p for p in _run(root, [*deleted_cmd, before_ref]).splitlines() if p.strip())
    return CollectResult(
        pairs=pairs, all_changed_paths=tuple(all_paths), deleted_paths=deleted
    )


def _unborn_paths(root: Path, *, staged: bool) -> list[str]:
    if staged:
        return _run(
            root, ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"]
        ).splitlines()
    staged_paths = _run(
        root, ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"]
    ).splitlines()
    untracked = _run(
        root, ["git", "ls-files", "--others", "--exclude-standard"]
    ).splitlines()
    cached = _run(root, ["git", "ls-files", "--cached"]).splitlines()
    return list(dict.fromkeys([*staged_paths, *cached, *untracked]))


def _build_pairs(
    root: Path,
    paths: list[str],
    *,
    before_ref: str | None,
    use_staged_after: bool,
    renames: dict[str, str] | None = None,
) -> list[DiffPair]:
    pairs: list[DiffPair] = []
    renames = renames or {}
    for path in paths:
        path = path.strip()
        if not path or not is_checkable_file(path):
            continue
        old_path = renames.get(path, path)
        before = _git_show(root, before_ref, old_path) if before_ref is not None else None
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


def default_branch(root: Path, configured: str | None = None) -> str | None:
    """The branch this work will be merged into: configured, origin/HEAD, main or master."""
    candidates = [configured] if configured else []
    proc = subprocess.run(
        ["git", "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 0 and proc.stdout.strip():
        candidates.append(proc.stdout.strip())
    candidates += ["origin/main", "main", "origin/master", "master"]
    for ref in candidates:
        if ref and _ref_exists(root, ref):
            return ref
    return None


def branch_changed_paths(root: Path, base_branch: str | None = None) -> tuple[str, ...]:
    """Files changed by the commits of the current branch (since it left the default
    branch). Empty on the default branch itself or when it cannot be determined."""
    if not _has_head(root):
        return ()
    ref = default_branch(root, base_branch)
    if ref is None:
        return ()
    proc = subprocess.run(
        ["git", "merge-base", ref, "HEAD"], cwd=root, capture_output=True, text=True, check=False
    )
    if proc.returncode != 0:
        return ()
    fork_point = proc.stdout.strip()
    out = _run(root, ["git", "diff", "--name-only", f"{fork_point}..HEAD"], check=False)
    return tuple(p for p in out.splitlines() if p.strip())


def _renamed_paths(root: Path, *, base: str, staged: bool) -> dict[str, str]:
    """Map new path → old path for files git reports as renamed."""
    cmd = ["git", "diff", "--name-status", "-M", "--diff-filter=R"]
    if staged:
        cmd.append("--cached")
    renames: dict[str, str] = {}
    for line in _run(root, [*cmd, base]).splitlines():
        parts = line.split("\t")
        if len(parts) == 3 and parts[0].startswith("R"):
            renames[parts[2]] = parts[1]
    return renames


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
