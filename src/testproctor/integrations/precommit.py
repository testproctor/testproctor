"""Install a git pre-commit hook that runs ``testproctor check --staged``."""

from __future__ import annotations

import stat
import subprocess
from pathlib import Path

HOOK_MARKER = "# testproctor-managed"
HOOK_SCRIPT = """\
#!/bin/sh
# testproctor-managed
# Runs testproctor on staged changes before commit.
if command -v testproctor >/dev/null 2>&1; then
  testproctor check --staged
  exit $?
fi
if command -v uv >/dev/null 2>&1; then
  uv run testproctor check --staged
  exit $?
fi
echo "testproctor: not found on PATH (install with: pip install testproctor)" >&2
exit 0
"""


class InitError(Exception):
    """Cannot install the hook (missing git, foreign hooksPath, etc.)."""


def init_precommit(repo: Path | None = None, *, force: bool = False) -> Path:
    """Write ``.git/hooks/pre-commit``. Returns the hook path."""
    root = repo or Path.cwd()
    git_dir = _git_dir(root)
    hooks_path = _hooks_dir(root, git_dir)
    hook_file = hooks_path / "pre-commit"

    if hook_file.exists() and not force:
        existing = hook_file.read_text(encoding="utf-8")
        if HOOK_MARKER not in existing:
            raise InitError(
                f"{hook_file} already exists and is not managed by testproctor. "
                "Re-run with --force to replace it, or merge manually."
            )

    hooks_path.mkdir(parents=True, exist_ok=True)
    hook_file.write_text(HOOK_SCRIPT, encoding="utf-8")
    mode = hook_file.stat().st_mode
    hook_file.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return hook_file


def _git_dir(root: Path) -> Path:
    git_file = root / ".git"
    if git_file.is_file():
        for line in git_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("gitdir:"):
                raw = line.split(":", 1)[1].strip()
                path = Path(raw)
                return path if path.is_absolute() else (root / path).resolve()
        raise InitError(f"unrecognized .git file in {root}")
    if git_file.is_dir():
        return git_file
    raise InitError(f"not a git repository: {root}")


def _hooks_dir(root: Path, git_dir: Path) -> Path:
    hooks_path_cfg = _git_config(root, "core.hooksPath")
    if hooks_path_cfg:
        configured = Path(hooks_path_cfg)
        if not configured.is_absolute():
            configured = (root / configured).resolve()
        try:
            configured.relative_to(git_dir.resolve())
        except ValueError as exc:
            raise InitError(
                f"core.hooksPath is set to {hooks_path_cfg} (outside .git). "
                "Install the hook via your existing hook manager, e.g. add "
                "`testproctor check --staged` to husky/lefthook."
            ) from exc
        return configured
    return git_dir / "hooks"


def _git_config(root: Path, key: str) -> str | None:
    proc = subprocess.run(
        ["git", "config", "--get", key],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    value = proc.stdout.strip()
    return value or None
