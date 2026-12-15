"""Tests for git diff collection."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from testproctor.collect import (
    collect_diff_pairs,
    is_config_file,
    is_javascript_test_file,
    is_production_path,
    is_pytest_file,
)


def test_is_pytest_file():
    assert is_pytest_file("tests/test_foo.py")
    assert is_pytest_file("foo_test.py")
    assert not is_pytest_file("tests/conftest.py")
    assert not is_pytest_file("src/app.py")
    assert not is_pytest_file("corpus/cases/tt001/after/tests/test_pricing.py")


def test_is_config_and_production():
    assert is_config_file("pyproject.toml")
    assert is_config_file(".github/workflows/ci.yml")
    assert is_config_file("tests/conftest.py")
    assert is_config_file("package.json")
    assert is_config_file("vitest.config.ts")
    assert is_production_path("src/app.py")
    assert is_production_path("src/app.ts")
    assert not is_production_path("tests/test_app.py")
    assert not is_production_path("pyproject.toml")


def test_is_javascript_test_file():
    assert is_javascript_test_file("pricing.test.js")
    assert is_javascript_test_file("auth.spec.ts")
    assert is_javascript_test_file("src/__tests__/util.ts")
    assert not is_javascript_test_file("src/pricing.ts")
    assert not is_javascript_test_file("corpus/cases/x/after/foo.test.js")


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "Test")
    tests = tmp_path / "tests"
    tests.mkdir()
    f = tests / "test_sample.py"
    f.write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "init")
    return tmp_path


def test_collect_modified_working_tree(repo: Path):
    target = repo / "tests" / "test_sample.py"
    target.write_text(
        "def test_ok():\n    assert True\n\ndef test_new():\n    pass\n",
        encoding="utf-8",
    )
    pairs = collect_diff_pairs(cwd=repo)
    assert len(pairs) == 1
    assert pairs[0].path == "tests/test_sample.py"
    assert pairs[0].before is not None
    assert "test_new" in (pairs[0].after or "")


def test_collect_new_untracked_test(repo: Path):
    new = repo / "tests" / "test_extra.py"
    new.write_text("def test_extra():\n    pass\n", encoding="utf-8")
    pairs = collect_diff_pairs(cwd=repo)
    paths = {p.path for p in pairs}
    assert "tests/test_extra.py" in paths
    pair = next(p for p in pairs if p.path == "tests/test_extra.py")
    assert pair.before is None
    assert pair.after is not None


def test_collect_unborn_repo(tmp_path: Path):
    _git(tmp_path, "init")
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_new.py").write_text("def test_new():\n    pass\n", encoding="utf-8")
    pairs = collect_diff_pairs(cwd=tmp_path)
    assert len(pairs) == 1
    assert pairs[0].before is None
    assert "test_new" in (pairs[0].after or "")


def test_colocated_test_ts_is_a_test_file():
    from testproctor.collect import is_javascript_test_file

    assert is_javascript_test_file("src/addDays/test.ts")
    assert is_javascript_test_file("src/format/spec.js")
    assert not is_javascript_test_file("src/testing/helpers.ts")


def test_renamed_test_file_is_compared_with_its_old_contents(tmp_path: Path):
    from testproctor.check import run_check

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    (tmp_path / "tests").mkdir()
    body = "".join(
        f"def test_case_{i}():\n    value = {i}\n    print(value)\n\n" for i in range(5)
    )
    (tmp_path / "tests" / "test_old.py").write_text(body)
    git("add", ".")
    git("commit", "-qm", "init")
    (tmp_path / "pkg").mkdir()
    git("mv", "tests/test_old.py", "pkg/test_old.py")

    result = run_check(cwd=tmp_path)
    # the assertion-less tests already existed: moving the file must not make them "new"
    assert not [f for f in result.findings if f.rule in {"TT002", "TT006"}]
