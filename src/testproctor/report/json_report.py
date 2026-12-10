"""JSON report formatter."""

from __future__ import annotations

import json
from dataclasses import asdict

from testproctor.model import CheckResult


def format_json(result: CheckResult) -> str:
    payload = {
        "findings": [asdict(f) for f in result.findings],
        "summary": {
            "errors": result.errors,
            "warnings": result.warnings,
            "total": len(result.findings),
        },
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)
