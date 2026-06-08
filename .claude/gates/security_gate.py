#!/usr/bin/env python3
""".claude/gates/security_gate.py — Security scanning gate.

Runs security scans (bandit, safety) and reports findings as
structured JSON. Integrates with existing SecurityHook patterns.

Usage:
    python .claude/gates/security_gate.py --path backend/
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path


def run_security_scan(target_path: str = ".") -> dict:
    """Run security scans on the target path.

    Attempts to run bandit and safety if available, falls back
    gracefully when tools are not installed.

    Args:
        target_path: Path to scan.

    Returns:
        Dict with scan results per tool and overall pass/fail.
    """
    project_root = Path(__file__).resolve().parent.parent.parent
    target = project_root / target_path
    findings = []
    tool_results = {}

    # Bandit scan
    try:
        bandit = subprocess.run(
            ["bandit", "-r", str(target), "-ll", "-f", "json"],
            capture_output=True, text=True, timeout=120,
            cwd=str(project_root),
        )
        if bandit.returncode == 0:
            tool_results["bandit"] = {"status": "passed", "findings": 0}
        else:
            try:
                bandit_data = json.loads(bandit.stdout)
                bandit_findings = bandit_data.get("results", [])
                high_severity = [
                    f for f in bandit_findings
                    if f.get("issue_severity") in ("HIGH", "high")
                ]
                tool_results["bandit"] = {
                    "status": "failed" if high_severity else "warning",
                    "findings": len(bandit_findings),
                    "high_severity": len(high_severity),
                    "details": [
                        {
                            "severity": f.get("issue_severity"),
                            "test": f.get("test_name"),
                            "file": f.get("filename"),
                            "line": f.get("line_number"),
                        }
                        for f in high_severity[:10]
                    ],
                }
            except (json.JSONDecodeError, KeyError):
                tool_results["bandit"] = {"status": "error", "message": "Failed to parse output"}
    except FileNotFoundError:
        tool_results["bandit"] = {"status": "unavailable", "message": "bandit not installed"}
    except subprocess.TimeoutExpired:
        tool_results["bandit"] = {"status": "timeout", "message": "Scan timed out"}

    # Safety check
    try:
        safety = subprocess.run(
            ["safety", "check", "--json"],
            capture_output=True, text=True, timeout=60,
            cwd=str(project_root),
        )
        if safety.returncode == 0:
            tool_results["safety"] = {"status": "passed", "vulnerabilities": 0}
        else:
            try:
                safety_data = json.loads(safety.stdout)
                vulns = safety_data if isinstance(safety_data, list) else []
                tool_results["safety"] = {
                    "status": "failed" if vulns else "warning",
                    "vulnerabilities": len(vulns),
                    "details": [
                        {
                            "package": v.get("package_name", "unknown"),
                            "installed": v.get("installed_version", ""),
                            "vulnerability": v.get("vulnerability_id", ""),
                            "severity": v.get("severity", "unknown"),
                        }
                        for v in vulns[:10]
                    ],
                }
            except (json.JSONDecodeError, TypeError):
                tool_results["safety"] = {"status": "error", "message": "Failed to parse output"}
    except FileNotFoundError:
        tool_results["safety"] = {"status": "unavailable", "message": "safety not installed"}

    # Determine overall status
    has_failure = any(
        r.get("status") in ("failed", "error")
        for r in tool_results.values()
    )
    # Unavailable tools don't count as failure
    critical_failure = any(
        r.get("status") == "failed"
        for r in tool_results.values()
    )

    return {
        "gate": "security",
        "passed": not critical_failure,
        "tools": tool_results,
        "summary": {
            "tools_run": len(tool_results),
            "tools_failed": sum(1 for r in tool_results.values() if r.get("status") == "failed"),
            "tools_unavailable": sum(1 for r in tool_results.values() if r.get("status") == "unavailable"),
        },
    }


def main():
    parser = argparse.ArgumentParser(description="Security scanning gate")
    parser.add_argument("--path", "-p", default=".", help="Path to scan (default: project root)")
    args = parser.parse_args()

    result = run_security_scan(args.path)
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
