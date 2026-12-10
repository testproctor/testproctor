"""Corpus battery: every seeded cheat must be detected."""

from testproctor.corpus import discover_cases, format_corpus_report, run_corpus


# testproctor: allow TT001, TT004 -- corpus grew with Jest/Vitest seed cases
def test_corpus_has_seed_cases():
    cases = discover_cases()
    assert len(cases) >= 15
    ids = {c.id for c in cases}
    assert "tt001_assertion_removed" in ids
    assert "tt009_coverage_threshold_lowered" in ids
    assert "js_tt001_expect_removed" in ids
    assert "js_tt006_empty_test" in ids


def test_corpus_all_cases_pass():
    results = run_corpus()
    failed = [r for r in results if not r.passed]
    assert not failed, format_corpus_report(results)
