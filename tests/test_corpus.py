"""Corpus battery: every seeded cheat must be detected."""

from testproctor.corpus import discover_cases, format_corpus_report, run_corpus


def test_corpus_has_seed_cases():
    cases = discover_cases()
    assert len(cases) >= 15
    ids = {c.id for c in cases}
    assert "tt001_assertion_removed" in ids
    assert "tt009_coverage_threshold_lowered" in ids
    assert "js_tt001_expect_removed" in ids
    assert "js_tt006_empty_test" in ids


def test_corpus_all_cases_pass():
    """Every case passes, except failures documented as known limitations."""
    results = run_corpus()
    failed = [r for r in results if not r.acceptable]
    assert not failed, format_corpus_report(results)


def test_corpus_has_negative_and_adversarial_cases():
    cases = discover_cases()
    assert sum(1 for c in cases if c.negative) >= 20
    assert sum(1 for c in cases if c.category == "adversarial") >= 10


def test_known_limitations_are_still_failing():
    """If a known limitation starts passing, drop the flag so it is guarded again."""
    stale = [r.case.id for r in run_corpus() if r.case.known_limitation and r.passed]
    assert not stale, f"remove known_limitation from: {stale}"
