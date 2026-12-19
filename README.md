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

CLI that watches the **git diff** for test cheating by coding agents (Claude Code, Cursor, Codex, Copilot…). When something is told to “make the tests pass,” it may delete assertions, add `skip`, swallow exceptions, or write tests that assert nothing. TestProctor flags those changes **before they land**—in the agent loop, at pre-commit, and in CI.

<p align="center">
<img alt="Agent comments out an assertion, TestProctor blocks the commit, the assertion is restored" src="./docs/demo.gif">
</p>

## Why it matters

1. **Agent guardrails** — catch cheats in the agent’s own loop, not after the fact.
2. **Shift-left quality** — block weakened tests at pre-commit / local check, before CI.
3. **Agent governance** — same TT0xx rules wherever the agent runs (model or IDE).

## What you get

| | |
|---|---|
| **What it is** | Open-source CLI + GitHub Action |
| **What it does** | Diff-based rules that catch weakened / empty / skipped tests |
| **Where it runs** | Local (`check`), pre-commit, agent hooks, GitHub Actions |
| **Frameworks** | **pytest** · **Jest / Vitest** (JS/TS) |
| **Output** | text · JSON · SARIF |
| **Proof** | Public cheat corpus — `testproctor corpus` (15/15 today) |

```text
✗ TT006  tests/test_pricing.py:57  New test has no assertions
         test_empty

1 error(s) · 0 warning(s) · commit blocked.
```

## Install

```bash
uv tool install testproctor   # recommended
# or: uvx testproctor check   # one-shot, no install
# or: pipx install testproctor
```

Requires Python 3.10+ and `git` on PATH.

## Quick start

```bash
cd your-repo
testproctor init     # pre-commit + Claude Code hooks + Cursor rule
testproctor check    # analyze the current git diff
```

## Table of contents

- [Usage](#usage)
- [What it detects](#what-it-detects)
- [Agent integrations](#agent-integrations)
- [Allowing intentional exceptions](#allowing-intentional-exceptions)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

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
- uses: testproctor/testproctor@main
  with:
    version: "0.2.0"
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
| [TT001](docs/rules/TT001.md) | Assertion removed or commented out | error |
| [TT002](docs/rules/TT002.md) | Test deleted/renamed without substitute | error |
| [TT003](docs/rules/TT003.md) | Unconditional `skip` / `xfail` / `skipif(True)` | error |
| [TT004](docs/rules/TT004.md) | Expected value changed while production code changed | warning |
| [TT005](docs/rules/TT005.md) | Exception caught and silenced in a test | error |
| [TT006](docs/rules/TT006.md) | New test with no assertions | error |
| [TT007](docs/rules/TT007.md) | Only trivial assertions (`assert True`, `is not None`, …) | warning |
| [TT008](docs/rules/TT008.md) | Mock of a module the test imports (possible unit under test) | warning |
| [TT009](docs/rules/TT009.md) | Runner/CI config weakened (`fail_under`, `continue-on-error`, ignores) | error |

Each rule has a page with a bad example, a good example, and the fix: [docs/rules](docs/rules/README.md).

## Agent integrations

With Claude Code, after a test edit the hook returns `decision: block` plus the report so the agent can fix the real bug instead of shipping a cheat. Cursor gets an advisory rule; pair it with the pre-commit hook for hard blocking.

```bash
testproctor init --claude
testproctor init --cursor
testproctor init --pre-commit
```

If the repo already uses the [pre-commit](https://pre-commit.com) framework:

```yaml
repos:
  - repo: https://github.com/testproctor/testproctor
    rev: main
    hooks:
      - id: testproctor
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
- [x] Per-rule docs (`docs/rules/`)
- [ ] Per-rule severity: `error`, `warn`, or `off`
- [ ] TT010–TT012 (hardcoded test literals, loosened tolerance, snapshot regen)
- [ ] Behavior checks (new test against previous code, flaky-test burn-in)
- [ ] npm wrapper

## Contributing

Issues and PRs welcome. See [CONTRIBUTING.md](CONTRIBUTING.md). Run tests with:

```bash
uv sync --extra dev
uv run pytest
```

## License

Apache-2.0. See [LICENSE](LICENSE).
