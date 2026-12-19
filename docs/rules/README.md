# Rules

Each TT0xx rule has a page with a bad example, a good example, and how to fix a
finding. Default severities are fixed in the current release.

| ID | Cheat | Default severity |
|----|--------|------------------|
| [TT000](TT000.md) | Allow directive without a reason | error |
| [TT001](TT001.md) | Assertion removed or commented out | error |
| [TT002](TT002.md) | Test deleted or renamed without a substitute | error |
| [TT003](TT003.md) | Unconditional `skip` / `xfail` / `skipif(True)` | error |
| [TT004](TT004.md) | Expected value changed while production code changed | warning |
| [TT005](TT005.md) | Exception caught and silenced in a test | error |
| [TT006](TT006.md) | New test with no assertions | error |
| [TT007](TT007.md) | Only trivial assertions | warning |
| [TT008](TT008.md) | Mock of a module the test imports | warning |
| [TT009](TT009.md) | Runner/CI config weakened | error |

Allow an intentional exception with a reason:

```python
assert discount(100) == 0  # testproctor: allow TT004 -- pricing change in JIRA-123
```

A reason after `--` is required. Without it, TestProctor reports TT000.
