# Changelog

## 0.3.0

Focus: fewer false positives, an honest benchmark, and a release that can be installed from the Marketplace. See [docs/benchmark.md](docs/benchmark.md).

### Discoverability
- GitHub Action metadata lives at the repository root (`action.yml`), so the Action can be published to the Marketplace. The previous path `integrations/github-action` still works.
- `.pre-commit-hooks.yaml` lets repos add `id: testproctor` to the pre-commit framework.
- Each rule has a page in `docs/rules/` with a bad example, a good example, and the fix. SARIF `helpUri` points at those pages.
- README demo, `CONTRIBUTING.md`, and issue templates.

### Benchmark
- `testproctor corpus` now reports precision, recall and false-positive rate per rule and per language.
- Corpus grew from 15 to 65 cases, including 35 legitimate changes that must not be flagged and 15 adversarial cheats.
- Cases can declare `allow_rules` and `known_limitation`.

### Exceptions added by the change itself
- New **TT010** (warning): a `testproctor: allow` comment added in the same change it excuses is still honoured but reported, so a reviewer sees every new exception, including those an agent wrote for itself. Set it to `error` to forbid them.
- Claude Code hook and Cursor rule tell the agent not to add allow comments unless the user asked for them.

### Harder to evade
- Renamed tests are paired with their previous version, so TT001/TT004 still apply after a rename.
- New **TT011** (warning): an assertion swapped for a check on a different value while the assertion count stays the same.

- Data tables are analysed: a changed expected value in an `it.each` / `@pytest.mark.parametrize` row is TT004, a removed row is TT001, and folding tests into a table is no longer reported as TT002.
- Uncommitted checks (pre-commit, agent hooks) consider production code already committed on the branch (`base_branch`, auto-detected), so TT004 works inside the agent loop.

### Agent hook
- Warnings are passed to Claude Code on Stop as non-blocking context, asking the agent to tell the user about them.
- The Stop hook no longer blocks twice in a row (`stop_hook_active`); remaining findings are shown to the user.

### Clearer reports
- Each rule present in a report gets a "How to resolve" line (also in JSON `action` and SARIF `help`).
- Findings are grouped by file.
- TT002 points where the deleted test used to be in the new file (an allow comment there applies) and shows its previous line; TT001 points at the comment when an assertion was commented out and shows the previous line.
- TT004 shows what is checked and the value change (`expect(x).toBe: 'a' → 'b'`); reordering assertions is no longer a change.
- TT001 no longer lists an assertion whose arguments changed as removed; TT002 recognises a test renamed while its checks were adjusted.

### Configuration
- New `[tool.testproctor]` (or `.testproctor.toml`): `fail_on`, `disable`, per-rule `severity`.
- New `check --fail-on {error,warning,never}` and `--disable TT00x,...`.
- **Default change:** TT002 (test deleted/renamed) is now a warning and no longer fails the check by default.

### Fewer false positives
- TT001: rewording/reformatting an assertion is no longer a removal; fires on net loss of assertions or commented-out ones.
- TT002: tests moved to another file, or deleted together with their module, are not flagged.
- TT003: `pytest.skip` inside `if`/`except`, conditional `xfail(cond)` and `test.skipIf(cond)` are not unconditional.
- TT005: the `try / except / else: pytest.fail()` idiom is not "silenced".
- TT006: recognises `self.assert*`, `mock.assert_*`, `np.testing.assert_*`, `expect().not/.resolves/.rejects`, `assert()` and helpers defined in the same file.
- TT007: only new or changed tests are checked.
- TT008: patching a dependency is no longer flagged; only mocks that replace the unit under test.
- TT009: `--ignore-scripts` / `--ignore-installed` are not test exclusions.
- Renamed or moved test files are compared with their previous contents instead of looking new.

### New detections
- TT001: assertion hidden under `if False:`, `pytest.raises(X)` broadened to `Exception`, `unittest` assertion removed, `expect().not` removed.
- TT003: `describe.skip` / `xdescribe`.
- TT005: `contextlib.suppress(...)`.
- TT007: tautologies (`assert x == x`, `expect(x).toBe(x)`).
- TT009: `--deselect` added to runner options.

### Other
- `// testproctor: allow TTxxx -- reason` works in JS/TS files.
- Colocated `test.ts` / `spec.ts` files are recognised as tests.
- Clearer output when there is nothing to check, and a reminder that findings are heuristic.
