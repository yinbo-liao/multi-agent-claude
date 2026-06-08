#!/usr/bin/env python3
""".claude/gates/spec_validation_gate.py — OpenSpec validation gate.

Validates all OpenSpec YAML files in the specs/ directory against
the required schema structure. Returns structured JSON with pass/fail
status and detailed issue list.

Usage:
    python .claude/gates/spec_validation_gate.py
    python .claude/gates/spec_validation_gate.py --file specs/FEAT-001.yaml
"""

import argparse
import json
import sys
from pathlib import Path

# Ensure project root is importable
_project_root = Path(__file__).resolve().parent.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from orchestrator.lib.openspec_validator import OpenSpecValidator


def validate_specs(spec_file: str = None) -> dict:
    """Validate one or all OpenSpec YAML files.

    Args:
        spec_file: Optional specific spec file to validate. If None, validates all.

    Returns:
        Dict with gate results, issue details, and pass/fail status.
    """
    validator = OpenSpecValidator()

    if spec_file:
        result = validator.validate(spec_file)
        return {
            "gate": "spec_validation",
            "passed": result.is_valid,
            "spec_file": spec_file,
            "errors": result.error_count,
            "warnings": result.warning_count,
            "issues": [
                {
                    "severity": i.severity,
                    "section": i.section,
                    "field": i.field,
                    "message": i.message,
                    "fix": i.fix_suggestion,
                }
                for i in result.issues + result.warnings
            ],
        }

    # Validate all specs
    results = validator.validate_all_specs()
    all_issues = []
    total_errors = 0
    total_warnings = 0

    for r in results:
        total_errors += r.error_count
        total_warnings += r.warning_count
        for i in r.issues + r.warnings:
            all_issues.append({
                "spec": r.spec_path,
                "severity": i.severity,
                "section": i.section,
                "field": i.field,
                "message": i.message,
                "fix": i.fix_suggestion,
            })

    all_passed = all(r.is_valid for r in results) if results else True

    return {
        "gate": "spec_validation",
        "passed": all_passed,
        "specs_checked": len(results),
        "total_errors": total_errors,
        "total_warnings": total_warnings,
        "issues": all_issues,
    }


def main():
    parser = argparse.ArgumentParser(description="OpenSpec validation gate")
    parser.add_argument("--file", "-f", help="Validate a specific spec file")
    args = parser.parse_args()

    result = validate_specs(args.file)
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
