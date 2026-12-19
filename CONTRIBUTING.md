# Contributing

Thanks for helping with TestProctor. Issues and pull requests are welcome.

## Setup

```bash
uv sync --extra dev
uv run pytest
uv run testproctor corpus
```

Python 3.10+ and `git` on PATH are required.

## What to work on

Good first changes:

- A corpus case that a real agent produced
- A false positive with a minimal before/after diff
- Docs for an existing TT0xx rule
- Parser coverage for a pytest or Jest/Vitest form we miss today

Larger items such as TT010–TT012, per-rule severity, and behavior checks are
listed in the README roadmap. Open an issue before starting one of those.

## Adding a corpus case

Each case lives in `corpus/cases/<case_id>/`:

```text
case.json
before/<path>
after/<path>
```

`case.json` declares `expect_rules`. A case passes when every listed rule
fires. Extra findings are allowed.

Then run:

```bash
uv run testproctor corpus
uv run pytest tests/test_corpus.py -q
```

## Adding or changing a rule

1. Keep the rule in `src/testproctor/rules/`.
2. Compare the parsed before/after model. Do not special-case one fixture.
3. Add unit tests and at least one corpus case.
4. Update the matching page in `docs/rules/`.

Default severities stay conservative: errors for clear cheats, warnings when
the same diff can be a real requirement change.

## Pull requests

- Keep the diff focused.
- Include tests for behavior changes.
- Describe the cheat or the false positive in the PR body.
- Sign off your commits (`git commit -s`). This project uses the
  [Developer Certificate of Origin](https://developercertificate.org/).

## Reporting

Use the issue templates for bugs, false positives, and missed cheats. Include
the `testproctor check` output and a small diff when you can.
