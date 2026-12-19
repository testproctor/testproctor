"""Supply-chain pins for the Action manifests and CI workflow."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACTION_FILES = (
    ROOT / "action.yml",
    ROOT / "integrations" / "github-action" / "action.yml",
)


def test_action_manifests_pin_installs_and_nested_actions():
    texts = [path.read_text(encoding="utf-8") for path in ACTION_FILES]
    assert texts[0].split("runs:", 1)[1] == texts[1].split("runs:", 1)[1]
    for text in texts:
        assert "pip install --upgrade pip" not in text
        assert "pip install testproctor\n" not in text
        assert 'pip install "pip==26.3.1"' in text
        assert "version must be a pinned release" in text
        assert "actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065" in text
        assert "github/codeql-action/upload-sarif@536ab0cf61cdc964bbc218ac93b5274e7c297b2c" in text


def test_ci_uses_lockfile_and_pinned_actions():
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "uv sync --frozen --extra dev" in text
    assert "pip install" not in text
    assert "actions/checkout@11d5960a326750d5838078e36cf38b85af677262" in text
    assert "astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951" in text
    assert "@v4" not in text
    assert "@v5" not in text


def test_publish_workflow_uses_trusted_publishing():
    text = (ROOT / ".github" / "workflows" / "publish.yml").read_text(encoding="utf-8")
    build, publish = text.split("\n  publish:\n", 1)
    assert "name: pypi" in publish
    assert "id-token: write" in publish
    assert "id-token: write" not in build
    assert "uv publish" in publish
    assert "secrets." not in text
    assert "password" not in text.lower()
    assert "actions/checkout@11d5960a326750d5838078e36cf38b85af677262" in text
    assert "astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951" in text
    assert "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02" in text
    assert "actions/download-artifact@d3f86a106a0bac45b974a628896c90dbdf5c8093" in text
    assert "astral-sh/attest-action@39b6ce43875c196a579e31635b11aa2a2036384a" in text
    assert "@v4" not in text
    assert "@v5" not in text
