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
| **Benchmark** | `testproctor corpus`: precision/recall per rule on cheats *and* legitimate changes ([docs/benchmark.md](docs/benchmark.md)) |

```text
✗ TT001  tests/test_pricing.py:12  Assertion removed from an existing test
         test_total: - assert total(0) == 0 (was line 14)

How to resolve:
  TT001  Restore the assertion, or replace it with an equivalent check. If the behaviour it checked was removed on purpose, say so with an allow comment above the test.
  Intentional? Add `# testproctor: allow TTxxx -- reason` (`// ...` in JS/TS) on the reported line or the line above it.

1 error(s) · 0 warning(s) in 1 file(s) · failing (fail-on=error). Findings are heuristic signals for review, not proof of cheating.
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
- uses: testproctor/testproctor@v0.3.0
  with:
    version: "0.3.0"
    base: ${{ github.event.pull_request.base.sha }}
```

Or plain CLI:

```bash
testproctor check --base main --format sarif > testproctor.sarif
# also: --format json | text
```

Exit codes: `0` nothing at or above `--fail-on` · `1` findings at or above `--fail-on` (default: `error`) · `2` usage, git or configuration error.

### Configuration

Findings are **heuristic signals for review**, not proof of cheating. Tune them per project in `pyproject.toml` (or a top-level `.testproctor.toml`):

```toml
[tool.testproctor]
fail_on = "error"        # error | warning | never
disable = ["TT007"]      # rules to skip entirely
base_branch = "main"     # optional, auto-detected (origin/HEAD, main, master)

[tool.testproctor.severity]
TT002 = "error"          # error | warning | off
```

Uncommitted checks (pre-commit, agent hooks) also take into account production code already committed on the current branch since it left `base_branch`, so an expected value edited after a committed refactor still gets TT004.

One-off overrides: `testproctor check --fail-on warning --disable TT004,TT007`. The same configuration applies to the pre-commit hook, the Claude Code hook and the GitHub Action.

Full Action docs: [docs/github-action.md](docs/github-action.md).

### Cheat corpus

```bash
testproctor corpus
```

Runs the before/after battery under [`corpus/`](corpus/): seeded cheats, adversarial variants and **legitimate changes that must not be flagged**. It prints precision, recall and false-positive rate per rule. Methodology, current numbers and a run on real open-source repositories: [docs/benchmark.md](docs/benchmark.md).

## What it detects

| ID | Cheat | Default severity |
|----|--------|------------------|
| [TT001](docs/rules/TT001.md) | Assertion removed, commented out, or expected exception broadened | error |
| [TT002](docs/rules/TT002.md) | Test deleted/renamed without substitute | warning |
| [TT003](docs/rules/TT003.md) | Unconditional `skip` / `xfail` / `skipif(True)` / `describe.skip` | error |
| [TT004](docs/rules/TT004.md) | Expected value changed while production code changed | warning |
| [TT005](docs/rules/TT005.md) | Exception caught and silenced in a test (incl. `contextlib.suppress`) | error |
| [TT006](docs/rules/TT006.md) | New test with no assertions | error |
| [TT007](docs/rules/TT007.md) | New/changed test with only trivial assertions (`assert True`, `is not None`, `x == x`, …) | warning |
| [TT008](docs/rules/TT008.md) | New mock replaces the unit under test | warning |
| [TT009](docs/rules/TT009.md) | Runner/CI config weakened (`fail_under`, `continue-on-error`, ignores, `--deselect`) | error |
| [TT010](docs/rules/TT010.md) | `testproctor: allow` exception added in this change | warning |
| [TT011](docs/rules/TT011.md) | Assertion swapped for a check on a different value (same count) | warning |

Renamed tests are compared with their previous version (when they still check mostly the same things), so renaming a test does not hide a removed assertion or a changed expected value.

Every rule is a heuristic: a finding means "worth a look", not "this is a cheat". Severities are defaults; see [Configuration](#configuration). Known limitations are listed in [docs/benchmark.md](docs/benchmark.md#known-limitations). Each rule has a page with a bad example, a good example, and the fix: [docs/rules](docs/rules/README.md).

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
    rev: v0.3.0
    hooks:
      - id: testproctor
```

## Allowing intentional exceptions

```python
assert discount(100) == 0  # testproctor: allow TT004 -- pricing change in JIRA-123
```

A reason after `--` is required. In JS/TS use `// testproctor: allow TT001 -- reason`. Put it on the reported line or the line above.

An exception added in the same change it excuses still applies, but is reported as **TT010** so reviewers see it, including any an agent wrote for itself. Set `TT010 = "error"` under `[tool.testproctor.severity]` to forbid that.

## Roadmap

- [x] pytest rules TT001–TT009
- [x] text / JSON / SARIF output
- [x] pre-commit, Claude Code hooks, Cursor rule
- [x] GitHub Action (SARIF upload)
- [x] Public cheat corpus / benchmark (`testproctor corpus`)
- [x] Jest / Vitest (JS/TS via tree-sitter)
- [x] Per-rule docs (`docs/rules/`)
- [x] Per-rule severity: `error`, `warning`, or `off`
- [ ] Hardcoded test literals in production, loosened tolerance, snapshot regen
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
