"""Claude Code hook handler and settings installer."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from testproctor.check import CollectError, run_check
from testproctor.collect import is_checkable_file, is_production_path
from testproctor.integrations.precommit import InitError
from testproctor.report.text import format_text

HOOK_MARKER = "testproctor-managed"

SETTINGS_HOOKS: dict[str, Any] = {
    "PostToolUse": [
        {
            "matcher": "Edit|Write",
            "hooks": [
                {
                    "type": "command",
                    "command": "testproctor hook claude",
                    "timeout": 30,
                }
            ],
        }
    ],
    "Stop": [
        {
            "hooks": [
                {
                    "type": "command",
                    "command": "testproctor hook claude --event stop",
                    "timeout": 30,
                }
            ],
        }
    ],
}


def run_claude_hook(
    *,
    event: str | None = None,
    stdin_data: str | None = None,
    cwd: Path | None = None,
) -> int:
    """Handle a Claude Code hook invocation.

    Reads event JSON from stdin. On test-cheat errors, returns JSON that feeds
    the findings back to Claude (``decision: block``) so it can fix them.
    Exit 0 always when JSON feedback is printed (Claude Code applies the fields).
    """
    raw = stdin_data if stdin_data is not None else sys.stdin.read()
    payload: dict[str, Any] = {}
    if raw.strip():
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            # Non-JSON stdin: still run a full check (e.g. manual testing)
            payload = {}

    hook_event = _normalize_event(
        event or payload.get("hook_event_name") or "PostToolUse"
    )
    root = _resolve_cwd(cwd, payload)

    if hook_event in {"PostToolUse", "PostToolUseFailure"}:
        if not _should_check_tool_event(payload):
            return 0

    try:
        result = run_check(cwd=root)
    except CollectError as exc:
        # Don't block the agent on environment issues
        _emit_context(
            hook_event,
            f"testproctor could not run ({exc}). Fix the repo/git setup, then re-check.",
        )
        return 0

    # Claude Code sets stop_hook_active when it is already continuing because of a
    # Stop hook: never block or re-prompt twice, or the agent could loop forever.
    stop_active = hook_event == "Stop" and bool(payload.get("stop_hook_active"))

    if not result.failed:
        if result.findings and hook_event == "Stop" and not stop_active:
            _emit_context(hook_event, _WARNINGS_NOTE + format_text(result))
        return 0

    if stop_active:
        _emit_user_message(
            "testproctor still reports problems in the tests after the agent's last "
            "attempt. Review them before accepting the change:\n\n" + format_text(result)
        )
        return 0

    reason = (
        "testproctor flagged changes that weaken the tests. Fix them before continuing "
        "(do not delete assertions, skip tests, or weaken CI to make tests pass). "
        "Do not add `testproctor: allow` comments yourself unless the user explicitly "
        "asked for that exception: new allow comments are reported to reviewers (TT010). "
        "If you believe a finding is a false positive, stop and explain it to the user.\n\n"
        + format_text(result)
    )
    _emit_block(hook_event, reason)
    return 0


def init_claude(repo: Path | None = None, *, force: bool = False) -> Path:
    """Merge testproctor hooks into ``.claude/settings.json``. Returns the path."""
    root = repo or Path.cwd()
    if not (root / ".git").exists() and not (root / ".git").is_file():
        # soft check — still allow init in a project folder
        pass

    claude_dir = root / ".claude"
    settings_path = claude_dir / "settings.json"
    claude_dir.mkdir(parents=True, exist_ok=True)

    existing: dict[str, Any] = {}
    if settings_path.exists():
        try:
            existing = json.loads(settings_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise InitError(f"invalid JSON in {settings_path}: {exc}") from exc
        if not force and _has_foreign_hooks(existing):
            # Allow merge if our marker is present or hooks empty of conflict
            if not _already_managed(existing) and _hooks_conflict(existing):
                raise InitError(
                    f"{settings_path} already has hooks. "
                    "Re-run with --force to merge/replace testproctor hooks."
                )

    hooks = dict(existing.get("hooks") or {})
    hooks.update(SETTINGS_HOOKS)
    existing["hooks"] = hooks
    existing.setdefault("_testproctor", HOOK_MARKER)

    settings_path.write_text(
        json.dumps(existing, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return settings_path


def _normalize_event(name: str) -> str:
    key = name.strip()
    aliases = {
        "stop": "Stop",
        "posttooluse": "PostToolUse",
        "posttoolusefailure": "PostToolUseFailure",
    }
    return aliases.get(key.lower(), key)


def _resolve_cwd(cwd: Path | None, payload: dict[str, Any]) -> Path:
    if cwd is not None:
        return cwd
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env:
        return Path(env)
    cwd_field = payload.get("cwd")
    if isinstance(cwd_field, str) and cwd_field:
        return Path(cwd_field)
    return Path.cwd()


def _should_check_tool_event(payload: dict[str, Any]) -> bool:
    """Skip unrelated edits (e.g. README) to keep the agent loop fast."""
    tool_input = payload.get("tool_input") or {}
    file_path = tool_input.get("file_path") or tool_input.get("path")
    if not isinstance(file_path, str) or not file_path:
        # Unknown shape — run check to be safe
        return True
    # Normalize to forward slashes for matchers
    rel = file_path.replace("\\", "/")
    name = Path(rel).name
    if is_checkable_file(rel) or is_production_path(rel):
        return True
    # Also catch nested paths where only the basename is test-like
    if name.startswith("test_") or name.endswith("_test.py"):
        return True
    return False


def _emit_block(hook_event: str, reason: str) -> None:
    # Cap reason for Claude Code (~10k); keep head of report
    if len(reason) > 9000:
        reason = reason[:9000] + "\n…(truncated)"
    payload = {
        "decision": "block",
        "reason": reason,
        "hookSpecificOutput": {
            "hookEventName": hook_event,
            "additionalContext": reason,
        },
    }
    print(json.dumps(payload, ensure_ascii=False))


_WARNINGS_NOTE = (
    "testproctor (non-blocking): the changes below to tests or test configuration deserve "
    "the user's attention. Do not change code just to silence them. In your final answer, "
    "tell the user about each one in plain words. For TT004 (an expected value changed "
    "while production code changed), ask the user to confirm the new value is the intended "
    "behaviour and not the output of a bug.\n\n"
)


def _emit_user_message(message: str) -> None:
    if len(message) > 9000:
        message = message[:9000] + "\n…(truncated)"
    print(json.dumps({"systemMessage": message}, ensure_ascii=False))


def _emit_context(hook_event: str, message: str) -> None:
    payload = {
        "hookSpecificOutput": {
            "hookEventName": hook_event,
            "additionalContext": message,
        }
    }
    print(json.dumps(payload, ensure_ascii=False))


def _already_managed(settings: dict[str, Any]) -> bool:
    return settings.get("_testproctor") == HOOK_MARKER


def _has_foreign_hooks(settings: dict[str, Any]) -> bool:
    return bool(settings.get("hooks"))


def _hooks_conflict(settings: dict[str, Any]) -> bool:
    hooks = settings.get("hooks") or {}
    return any(k in hooks for k in ("PostToolUse", "Stop"))
