# Agent integrations

testproctor is meant to run **inside the agent loop**, not only at commit/CI time.
When the agent weakens a test to get a green suite, the hook feeds the finding
back so it can fix the real bug instead.

## One-shot setup

```bash
pip install testproctor   # or: uvx testproctor
testproctor init          # pre-commit + Claude Code + Cursor
```

Or pick targets:

```bash
testproctor init --claude
testproctor init --cursor
testproctor init --pre-commit
```

`init --pre-commit` writes a git hook. If the repo already uses the
[pre-commit](https://pre-commit.com) framework, add this to
`.pre-commit-config.yaml` instead:

```yaml
repos:
  - repo: https://github.com/testproctor/testproctor
    rev: v0.3.0
    hooks:
      - id: testproctor
```

## Claude Code (native hook)

`init --claude` writes `.claude/settings.json` with:

- **PostToolUse** on `Edit|Write` → runs `testproctor hook claude`
- **Stop** → same check before the agent ends the turn

If there are **errors**, the hook returns `decision: "block"` plus the TT0xx
report. Claude Code shows that reason to the model so it can undo the cheat.

If there are only **warnings** (for example TT004, an expected value changed while
production code changed), the Stop hook passes them to the agent as non-blocking
context and asks it to tell the user about each one, so a value bent to match a bug
is surfaced in the agent's final answer instead of going unnoticed.

The hook never blocks twice in a row: when Claude Code is already continuing because
of a Stop hook (`stop_hook_active`), remaining findings are shown to the user as a
message and the agent is allowed to stop.

Requires `testproctor` on PATH (or use `uv run` by editing the command in
settings).

Manual check:

```bash
echo '{"hook_event_name":"PostToolUse","tool_input":{"file_path":"tests/test_x.py"}}' \
  | testproctor hook claude
```

## Cursor (project rule)

`init --cursor` writes `.cursor/rules/testproctor.mdc` so Cursor is instructed to
run `testproctor check` after editing tests and to fix findings instead of
silencing them.

Cursor has no PostToolUse equivalent today; the rule is advisory. Pair it with
the git pre-commit hook for hard blocking.

## Codex / other agents

Add to your agent instructions (AGENTS.md, etc.):

> After editing tests, run `testproctor check`. If it reports TT0xx errors, fix
> the implementation or restore real assertions — do not skip, delete asserts,
> or weaken CI.

## Allowing intentional exceptions

```python
assert new_value == 0  # testproctor: allow TT004 -- pricing rule changed in JIRA-123
```

A reason after `--` is required; without it the allow is ignored and TT000 fires.

An allow comment added in the same change it excuses is still honoured, but it is
reported as **TT010** (warning by default) so reviewers see every new exception —
including ones an agent wrote for itself. To forbid that in CI or in agent hooks:

```toml
[tool.testproctor.severity]
TT010 = "error"
```
