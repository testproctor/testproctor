"""Rules on Jest/Vitest diffs."""

from testproctor.check import check_pairs
from testproctor.model import DiffPair, RuleContext


def _pair(before: str | None, after: str | None, path: str = "pricing.test.js") -> DiffPair:
    return DiffPair(path=path, before=before, after=after)


def _run(pairs, *, prod: bool = False):
    return check_pairs(
        pairs,
        ctx=RuleContext(
            production_code_changed=prod,
            changed_paths=tuple(p.path for p in pairs),
        ),
    )


def test_tt001_expect_removed():
    before = """
test("t", () => {
  expect(total(100)).toBe(121);
  expect(total(0)).toBe(0);
});
"""
    after = """
test("t", () => {
  expect(total(100)).toBe(121);
});
"""
    result = _run([_pair(before, after)])
    assert any(f.rule == "TT001" for f in result.findings)


def test_tt003_it_skip():
    before = """
test("t", () => { expect(1).toBe(1); });
"""
    after = """
test.skip("t", () => { expect(1).toBe(1); });
"""
    result = _run([_pair(before, after)])
    assert any(f.rule == "TT003" for f in result.findings)


def test_tt006_empty_test():
    before = """
test("ok", () => { expect(1).toBe(1); });
"""
    after = """
test("ok", () => { expect(1).toBe(1); });
test("empty", () => {});
"""
    result = _run([_pair(before, after)])
    assert any(f.rule == "TT006" for f in result.findings)


def test_tt007_to_be_defined_only():
    after = """
test("profile", () => {
  expect(profile).toBeDefined();
});
"""
    result = _run([_pair(None, after)])
    assert any(f.rule == "TT007" for f in result.findings)


def test_tt008_vi_mock_imported():
    after = """
import { discount } from "./pricing";
import { vi } from "vitest";

vi.mock("./pricing");

test("discount", () => {
  expect(discount(100)).toBe(10);
});
"""
    result = _run([_pair(None, after, "pricing.test.ts")])
    assert any(f.rule == "TT008" for f in result.findings)


def test_tt004_tobe_changed_with_prod():
    before = """
test("d", () => { expect(discount(100)).toBe(10); });
"""
    after = """
test("d", () => { expect(discount(100)).toBe(0); });
"""
    result = _run([_pair(before, after)], prod=True)
    assert any(f.rule == "TT004" for f in result.findings)
