# Cheat corpus

Public battery of before/after diffs that coding agents commonly produce when told
to “make the tests pass.” Each case declares which TT0xx rules must fire.

Includes **pytest** and **Jest/Vitest** (JS/TS) seeds.

## Run

```bash
testproctor corpus
# or
uv run pytest tests/test_corpus.py -q
```

## Layout

```text
corpus/cases/<case_id>/
  case.json          # metadata + expect_rules
  before/<path>      # file before the cheat (optional if new file)
  after/<path>       # file after the cheat
```

## Scoring

A case **passes** when every `expect_rules` ID appears in the findings.
Extra findings are allowed (agents often stack cheats).

This corpus is the seed for the public “X% of agent cheats caught” benchmark.
