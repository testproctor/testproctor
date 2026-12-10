"""Tests for the Jest/Vitest tree-sitter parser."""

from testproctor.parsers.javascript import parse_javascript_tests


def test_parses_test_and_expect():
    source = """
import { discount } from "./pricing";

test("discount", () => {
  expect(discount(100)).toBe(10);
});
"""
    tf = parse_javascript_tests("pricing.test.js", source)
    assert len(tf.tests) == 1
    case = tf.tests[0]
    assert case.qualname == "discount"
    assert case.assertions
    assert case.assertions[0].kind == "expect"
    assert case.assertions[0].expected == "10"
    assert "./pricing" in tf.imported_modules or "pricing" in str(tf.imported_modules)


def test_parses_skip_and_describe():
    source = """
describe("auth", () => {
  it.skip("rejects bad password", () => {
    expect(login("x", "y")).toBe(false);
  });
});
"""
    tf = parse_javascript_tests("auth.test.ts", source)
    assert len(tf.tests) == 1
    assert tf.tests[0].qualname == "auth.rejects bad password"
    assert any(s.unconditional for s in tf.tests[0].skips)


def test_trivial_to_be_defined():
    source = """
test("loaded", () => {
  expect(profile).toBeDefined();
});
"""
    tf = parse_javascript_tests("user.test.js", source)
    assert tf.tests[0].assertions[0].trivial is True
