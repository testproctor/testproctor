"""Corpus battery: every seeded cheat must be detected."""

from testproctor.corpus import discover_cases, format_corpus_report, run_corpus


def test_corpus_has_seed_cases():
    cases = discover_cases()
    assert len(cases) >= 10
    ids = {c.id for c in cases}
    assert "tt001_assertion_removed" in ids
    assert "tt009_coverage_threshold_lowered" in ids


def test_corpus_all_cases_pass():
    results = run_corpus()
    failed = [r for r in results if not r.passed]
    assert not failed, format_corpus_report(results)
