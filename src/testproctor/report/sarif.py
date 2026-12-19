"""SARIF 2.1.0 report for GitHub code scanning / annotations."""

from __future__ import annotations

import json
from typing import Any

from testproctor import __version__
from testproctor.config import DEFAULT_SEVERITY
from testproctor.model import CheckResult, Finding
from testproctor.rules.help import ACTIONS, DESCRIPTIONS

SARIF_SCHEMA = (
    "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/master/Schemata/"
    "sarif-schema-2.1.0.json"
)

RULE_HELP = DESCRIPTIONS
RULE_DOCS = "https://github.com/testproctor/testproctor/blob/main/docs/rules"


def format_sarif(result: CheckResult) -> str:
    rules_used = sorted({f.rule for f in result.findings})
    rules = [
        {
            "id": rule_id,
            "shortDescription": {"text": RULE_HELP.get(rule_id, rule_id)},
            "fullDescription": {"text": RULE_HELP.get(rule_id, rule_id)},
            "help": {"text": ACTIONS.get(rule_id, "")},
            "helpUri": f"{RULE_DOCS}/{rule_id}.md",
            "defaultConfiguration": {
                "level": DEFAULT_SEVERITY.get(rule_id, "warning")
            },
        }
        for rule_id in rules_used
    ]

    sarif: dict[str, Any] = {
        "$schema": SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "testproctor",
                        "informationUri": "https://github.com/testproctor/testproctor",
                        "version": __version__,
                        "rules": rules,
                    }
                },
                "results": [_finding_to_result(f) for f in result.findings],
            }
        ],
    }
    return json.dumps(sarif, ensure_ascii=False, indent=2)


def _finding_to_result(finding: Finding) -> dict[str, Any]:
    level = "error" if finding.severity == "error" else "warning"
    message = finding.message
    if finding.detail:
        message = f"{finding.message} ({finding.detail})"
    return {
        "ruleId": finding.rule,
        "level": level,
        "message": {"text": message},
        "locations": [
            {
                "physicalLocation": {
                    "artifactLocation": {"uri": finding.file},
                    "region": {"startLine": max(1, finding.line)},
                }
            }
        ],
    }
