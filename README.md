# TestProctor

<div align="center">
<img alt="PyPI" src="https://img.shields.io/pypi/v/testproctor">
<img alt="Python" src="https://img.shields.io/pypi/pyversions/testproctor">
<img alt="License" src="https://img.shields.io/pypi/l/testproctor">
<img alt="CI" src="https://github.com/testproctor/testproctor/actions/workflows/ci.yml/badge.svg">
</div>

<p align="center">
🇺🇸 <a href="./README.md">English</a> | 🇪🇸 <a href="./README.es.md">Español</a>
</p>

**Your agent says the tests pass. TestProctor checks it didn’t cheat.**

Built for engineering and platform teams rolling out coding agents (Claude Code, Cursor, Codex, and friends). When an agent is told to “make the tests pass,” it sometimes deletes assertions, adds `skip`, swallows exceptions, or writes tests that assert nothing. TestProctor inspects the git diff and flags those cheats—in the agent loop, at pre-commit, and in CI.

> [!NOTE]
> Supports **pytest** and **Jest/Vitest** (JS/TS) on the same rule engine.

## Table of contents

- [Install](#install)
- [Quick start](#quick-start)
- [Usage](#usage)
- [What it detects](#what-it-detects)
- [Agent integrations](#agent-integrations)
- [Allowing intentional exceptions](#allowing-intentional-exceptions)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

## Install

Recommended (isolated CLI tool):

```bash
uv tool install testproctor
```

One-shot without installing:

```bash
uvx testproctor check
```

Alternative:

```bash
pipx install testproctor
```

Requires Python 3.10+ and `git` on PATH.

## Quick start

```bash
cd your-repo
testproctor init    # pre-commit + Claude Code hooks + Cursor rule
testproctor check    # analyze the current git diff
```

Example output:

```text
✗ TT006  tests/test_pricing.py:57  New test has no assertions
         test_empty

1 error(s) · 0 warning(s) · commit blocked.
```

## Usage

### Local + agent loop

```bash
testproctor init
testproctor check
testproctor check --staged
```

`init` installs:

| Integration | What it does |
|-------------|--------------|
| Git pre-commit | Runs `testproctor check --staged` before commit |
| Claude Code | PostToolUse / Stop hooks feed TT0xx findings back to the model |
| Cursor | Project rule to run `check` after editing tests |

Details: [docs/agents.md](docs/agents.md).

### CI (team pipelines)

GitHub Action (recommended):

```yaml
- uses: actions/checkout@v4
  with:
    fetch-depth: 0
- uses: testproctor/testproctor/integrations/github-action@main
  with:
    version: "0.1.0"
    base: ${{ github.event.pull_request.base.sha }}
```

Or plain CLI:

```bash
testproctor check --base main --format sarif > testproctor.sarif
# also: --format json | text
```

Exit codes: `0` clean · `1` errors found · `2` usage/git error.

Full Action docs: [docs/github-action.md](docs/github-action.md).

### Cheat corpus

```bash
testproctor corpus
```

Runs the public before/after battery under [`corpus/`](corpus/) and prints detection rate. See [corpus/README.md](corpus/README.md).

## What it detects

| ID | Cheat | Default severity |
|----|--------|------------------|
| TT001 | Assertion removed or commented out | error |
| TT002 | Test deleted/renamed without substitute | error |
| TT003 | Unconditional `skip` / `xfail` / `skipif(True)` | error |
| TT004 | Expected value changed while production code changed | warning |
| TT005 | Exception caught and silenced in a test | error |
| TT006 | New test with no assertions | error |
| TT007 | Only trivial assertions (`assert True`, `is not None`, …) | warning |
| TT008 | Mock of a module the test imports (possible unit under test) | warning |
| TT009 | Runner/CI config weakened (`fail_under`, `continue-on-error`, ignores) | error |

## Agent integrations

With Claude Code, after a test edit the hook returns `decision: block` plus the report so the agent can fix the real bug instead of shipping a cheat. Cursor gets an advisory rule; pair it with the pre-commit hook for hard blocking.

```bash
testproctor init --claude
testproctor init --cursor
testproctor init --pre-commit
```

## Allowing intentional exceptions

```python
assert discount(100) == 0  # testproctor: allow TT004 -- pricing change in JIRA-123
```

A reason after `--` is required.

## Roadmap

- [x] pytest rules TT001–TT009
- [x] text / JSON / SARIF output
- [x] pre-commit, Claude Code hooks, Cursor rule
- [x] GitHub Action (SARIF upload)
- [x] Public cheat corpus / benchmark (`testproctor corpus`)
- [x] Jest / Vitest (JS/TS via tree-sitter)

## Contributing

Issues and PRs welcome. Run tests with:

```bash
uv sync --extra dev
uv run pytest
```

## License

Apache-2.0. See [LICENSE](LICENSE).
