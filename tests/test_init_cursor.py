"""Tests for Cursor rule installer."""

from pathlib import Path

from testproctor.integrations.cursor import RULE_MARKER, init_cursor


def test_init_cursor_writes_rule(tmp_path: Path):
    path = init_cursor(tmp_path)
    text = path.read_text(encoding="utf-8")
    assert RULE_MARKER in text
    assert "testproctor check" in text
    assert path.name == "testproctor.mdc"
