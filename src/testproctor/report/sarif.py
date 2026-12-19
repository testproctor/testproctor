"""SARIF 2.1.0 report for GitHub code scanning / annotations."""

from __future__ import annotations

import json
from typing import Any

from testproctor import __version__
from testproctor.model import CheckResult, Finding

SARIF_SCHEMA = (
    "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/master/Schemata/"
    "sarif-schema-2.1.0.json"
)

RULE_HELP: dict[str, str] = {
    "TT000": "Allow directive requires a reason after `--`.",
    "TT001": "An assertion was removed or commented out in an existing test.",
    "TT002": "A test was deleted or renamed without a substitute.",
    "TT003": "An unconditional skip/xfail was added to a test.",
    "TT004": "An expected value changed while production code also changed.",
    "TT005": "An exception is caught and silenced inside a test.",
    "TT006": "A new test has no assertions.",
    "TT007": "A test only contains trivial assertions.",
    "TT008": "The unit under test appears to be mocked.",
    "TT009": "Test runner or CI configuration was weakened.",
}

ERROR_RULES = frozenset(
    {"TT000", "TT001", "TT002", "TT003", "TT005", "TT006", "TT009"}
)
RULE_DOCS = "https://github.com/testproctor/testproctor/blob/main/docs/rules"


def format_sarif(result: CheckResult) -> str:
    rules_used = sorted({f.rule for f in result.findings})
    rules = [
        {
            "id": rule_id,
            "shortDescription": {"text": RULE_HELP.get(rule_id, rule_id)},
            "fullDescription": {"text": RULE_HELP.get(rule_id, rule_id)},
            "helpUri": f"{RULE_DOCS}/{rule_id}.md",
            "defaultConfiguration": {
                "level": "error" if rule_id in ERROR_RULES else "warning"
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
