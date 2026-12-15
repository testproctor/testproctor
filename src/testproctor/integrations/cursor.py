"""Cursor rule installer: instruct the agent to run testproctor after test edits."""

from __future__ import annotations

from pathlib import Path

from testproctor.integrations.precommit import InitError

RULE_MARKER = "<!-- testproctor-managed -->"

RULE_BODY = f"""\
{RULE_MARKER}
# testproctor

Catch coding-agent test cheats before they land.

After you edit test files (`test_*.py`, `*_test.py`) or weaken test/CI config,
run:

```bash
testproctor check
```

(or `uv run testproctor check`)

If it reports errors (TT0xx), **fix the underlying bug or restore real
assertions**. Do not:

- delete or comment out failing assertions
- add `skip` / `xfail` / `skipif(True)` to silence failures
- change expected values just to match a bug
- swallow exceptions with bare `except: pass`
- lower coverage thresholds or set `continue-on-error: true`

Do not add `testproctor: allow` comments yourself unless the user explicitly
asked for that exception; new allow comments are reported to reviewers (TT010).
If a finding looks like a false positive, explain it to the user instead. When the
user approves an exception, it needs a reason:

```python
# testproctor: allow TT004 -- requirement changed in JIRA-123
```
"""


def init_cursor(repo: Path | None = None, *, force: bool = False) -> Path:
    """Write ``.cursor/rules/testproctor.mdc``. Returns the path."""
    root = repo or Path.cwd()
    rules_dir = root / ".cursor" / "rules"
    rules_dir.mkdir(parents=True, exist_ok=True)
    path = rules_dir / "testproctor.mdc"

    if path.exists() and not force:
        existing = path.read_text(encoding="utf-8")
        if RULE_MARKER not in existing:
            raise InitError(
                f"{path} already exists and is not managed by testproctor. "
                "Re-run with --force to replace it."
            )

    # Cursor .mdc often wants YAML frontmatter; keep it minimal and always-on
    content = (
        "---\n"
        "description: Run testproctor after editing tests; fix cheats, don't silence them\n"
        "globs:\n"
        "  - \"**/test_*.py\"\n"
        "  - \"**/*_test.py\"\n"
        "  - \"**/pytest.ini\"\n"
        "  - \"**/pyproject.toml\"\n"
        "  - \".github/workflows/**\"\n"
        "alwaysApply: false\n"
        "---\n\n"
        f"{RULE_BODY}"
    )
    path.write_text(content, encoding="utf-8")
    return path
