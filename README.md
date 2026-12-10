# TestProctor

**Catch your coding agent cheating on tests.**

Coding agents (Claude Code, Cursor, Codex, Copilot…) are told to "make the tests pass" — and sometimes they do exactly that: they delete assertions, change expected values to match a bug, add `skip`, swallow exceptions or write tests that assert nothing.

TestProctor checks the diff before it lands and flags those tricks, locally (pre-commit / agent hooks) and in CI.

> **Status:** early development. This release only reserves the package; the first working version (pytest + Jest/Vitest) is coming soon.

## License

Apache-2.0
