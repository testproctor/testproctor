"""JSON report formatter."""

from __future__ import annotations

import json
from dataclasses import asdict

from testproctor.model import CheckResult
from testproctor.rules.help import action


def format_json(result: CheckResult) -> str:
    payload = {
        "findings": [{**asdict(f), "action": action(f.rule)} for f in result.findings],
        "summary": {
            "errors": result.errors,
            "warnings": result.warnings,
            "total": len(result.findings),
            "files_checked": result.files_checked,
            "fail_on": result.fail_on,
            "failed": result.failed,
        },
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)
