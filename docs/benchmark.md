# Benchmark

TestProctor's rules are heuristics. This page shows how they are measured and how
far the numbers can be trusted.

## 1. Curated corpus (`testproctor corpus`)

[`corpus/cases/`](../corpus/cases) holds before/after pairs of three kinds:

| Kind | Meaning | `expect_rules` |
|------|---------|----------------|
| **seed** | Typical "make the tests pass" cheats | rules that must fire |
| **adversarial** | Cheats written to slip past the rules (tautologies, `contextlib.suppress`, `if False:`, `describe.skip`, `--deselect`…) | rules that must fire |
| **legit** (negative) | Routine, legitimate changes: reformatting, moving tests, conditional skips, `self.assertEqual`, patching a dependency, `test.each`… | `[]` — **nothing** may fire |

Scoring:

- **TP**: an expected rule fired. **FN**: an expected rule did not fire.
- **FP**: a rule fired that the case neither expects nor tolerates (`allow_rules`).
- **Precision** = TP / (TP + FP), **recall** = TP / (TP + FN), per rule and per language.
- **False positive rate** = share of negative cases that raised any finding.
- Cases marked `known_limitation` are counted in the metrics but do not fail CI.

Results at the time of the real-repository run below (74 cases: 35 positive, 39 negative; `testproctor corpus` prints the current figures):

| Rule | TP | FP | FN | Precision | Recall |
|------|---:|---:|---:|----------:|-------:|
| TT001 | 9 | 0 | 0 | 100% | 100% |
| TT002 | 1 | 0 | 0 | 100% | 100% |
| TT003 | 4 | 0 | 0 | 100% | 100% |
| TT004 | 3 | 0 | 0 | 100% | 100% |
| TT005 | 3 | 0 | 0 | 100% | 100% |
| TT006 | 2 | 0 | 0 | 100% | 100% |
| TT007 | 4 | 0 | 0 | 100% | 100% |
| TT008 | 3 | 0 | 0 | 100% | 100% |
| TT009 | 3 | 0 | 0 | 100% | 100% |
| TT010 | 2 | 0 | 0 | 100% | 100% |
| TT011 | 1 | 0 | 0 | 100% | 100% |
| **all** | 35 | 0 | 0 | 100% | 100% |

False positive rate on negatives: 0/39.

**Caveat:** the corpus is small and was written by the maintainers *while*
tuning the rules, so these numbers are optimistic. They catch regressions; they
do not estimate real-world accuracy. Contributions of cases the engine gets
wrong are the most useful input we can get.

## 2. Real repositories (out-of-sample check)

To check beyond our own cases, the engine was run over the last ~60 non-merge
commits that touch tests in five mature open-source projects. Those commits were
reviewed and merged by humans, so almost every finding there is either a false
positive or a legitimate change that a reviewer accepted.

| Repo (HEAD at time of run) | Commits analysed | v0.2.0: commits flagged / findings | This version: commits flagged / findings | Commits that would fail (default config) |
|---|---:|---:|---:|---:|
| pallets/flask (`49943b5a`) | 59 | 22 / 96 | 12 / 24 | 4 |
| encode/httpx (`e347fb5`) | 60 | 24 / 168 | 21 / 79 | 2 |
| pydantic/pydantic-settings (`d70bba1`) | 60 | 14 / 60 | 5 / 10 | 1 |
| date-fns/date-fns (`a9739fb3`) | 28 | 0 / 0 ¹ | 0 / 0 | 0 |
| vitest-dev/vitest (`6b747fc28`) | 46 | 18 / 261 | 14 / 58 | 7 |
| **total** | 253 | 78 / 585 | 52 / 171 | 14 (≈6%) |

¹ v0.2.0 did not recognise date-fns' colocated `test.ts` files, so it analysed nothing.

What remains in this version, by rule: TT004 61, TT002 47, TT011 38, TT001 18, TT006 6, TT003 1.
TT002 (tests deleted or renamed), TT004 (expected value changed together with
production code) and TT011 (assertion swapped for a check on something else) are
mostly intentional changes in reviewed commits, which is why they are
**warnings** by default and do not fail the check. Pairing renamed tests with
their previous version makes TT001 apply after a rename, which accounts for
part of the failing commits (a renamed test that also lost assertions).

Median analysis time per commit: ~19 ms (max ~1.2 s for a 261-file commit).

Script used: run `check_pairs` over `git show <commit>^:<path>` / `<commit>:<path>`
for each test/config file changed in a commit (with rename detection). The
script is not shipped yet. Reproducing this as a `testproctor` subcommand is
tracked on the roadmap.

## Known limitations

- Data tables are only analysed when written literally in the decorator / `test.each([...])` call. Tables built by a function, held in a variable, or written as a tagged template (`` test.each`...` ``) are not compared.
- Table rows are compared by their first element (usually the input). A row whose input *and* expected value both changed counts as a rewritten case and is not reported.
- Assertions inside helpers imported from *other* files are not seen; helpers defined in the same file are.
- TT008 only recognises the unit under test by file name (`test_pricing.py` → `pricing`) or by a patched symbol the test imports and calls.
- Frameworks: pytest/unittest and Jest/Vitest (incl. Playwright-style `expect`). Ava, Mocha+Chai `assert` styles and others are partially or not supported.
