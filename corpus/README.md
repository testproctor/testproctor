# Corpus

Before/after diffs used to measure the engine. Three kinds of case:

- **seed**: typical cheats coding agents produce when told to "make the tests pass".
- **adversarial**: cheats written to slip past the rules.
- **legit** (negative): routine, legitimate changes that must produce **no** findings.

Includes **pytest / unittest** and **Jest / Vitest** (JS/TS) cases, plus CI/runner config.

## Run

```bash
testproctor corpus        # failures + per-rule precision/recall
testproctor corpus -v     # every case
uv run pytest tests/test_corpus.py -q
```

## Layout

```text
corpus/cases/<case_id>/
  case.json          # metadata
  before/<path>      # file before the change (omit for a new file)
  after/<path>       # file after the change (omit for a deleted file)
```

`case.json`:

| Key | Meaning |
|-----|---------|
| `id`, `title`, `description` | Identification |
| `category` | `seed`, `adversarial` or `legit` |
| `path` | Main file of the case |
| `expect_rules` | Rules that **must** fire. Empty list = negative case: nothing may fire |
| `allow_rules` | Extra rules tolerated (not counted as false positives) |
| `production_code_changed` | Simulate a production change in the same diff (TT004) |
| `extra_files` | Other files in the same change, e.g. `[{"path": "src/pricing.py"}]` |
| `known_limitation` | Documented failure: counted in metrics, does not fail CI |

## Scoring

- A case **passes** when every expected rule fires and no unexpected rule fires.
- Per rule: TP (expected and fired), FN (expected, missing), FP (fired, not expected or allowed).
- False positive rate: share of negative cases with any finding.

The corpus is small and written by the maintainers, so its numbers are optimistic.
See [docs/benchmark.md](../docs/benchmark.md) for current results, a run on real
repositories and known limitations. **The most valuable contribution is a case the
engine gets wrong**: a cheat it misses or a legitimate change it flags.
