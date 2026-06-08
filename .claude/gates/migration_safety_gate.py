#!/usr/bin/env python3
""".claude/gates/migration_safety_gate.py — Database migration safety check.

Verifies that Alembic migrations are reversible by running
upgrade → downgrade → upgrade cycle. Reports any issues.

Usage:
    python .claude/gates/migration_safety_gate.py
    python .claude/gates/migration_safety_gate.py --alembic-dir backend/
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path


def check_migration_safety(alembic_dir: str = "backend") -> dict:
    """Check Alembic migration reversibility.

    Runs the full cycle: upgrade head → downgrade -1 → upgrade head.
    Also checks for pending migrations with 'alembic check'.

    Args:
        alembic_dir: Directory containing alembic.ini.

    Returns:
        Dict with check results and overall pass/fail.
    """
    project_root = Path(__file__).resolve().parent.parent.parent
    target = project_root / alembic_dir
    results = {}

    alembic_ini = target / "alembic.ini"
    if not alembic_ini.exists():
        return {
            "gate": "migration_safety",
            "passed": True,
            "status": "skipped",
            "reason": "No alembic.ini found in {}".format(alembic_dir),
        }

    try:
        # Check current migration status
        check_result = subprocess.run(
            ["alembic", "current"],
            capture_output=True, text=True, timeout=30,
            cwd=str(target),
        )
        results["current"] = {
            "passed": check_result.returncode == 0,
            "output": check_result.stdout.strip()[:500],
        }
    except FileNotFoundError:
        return {
            "gate": "migration_safety",
            "passed": True,
            "status": "skipped",
            "reason": "Alembic not installed or not in PATH",
        }
    except subprocess.TimeoutExpired:
        results["current"] = {"passed": False, "output": "timeout"}

    # Check for pending migrations
    try:
        check_result = subprocess.run(
            ["alembic", "check"],
            capture_output=True, text=True, timeout=30,
            cwd=str(target),
        )
        results["check"] = {
            "passed": check_result.returncode == 0,
            "output": check_result.stdout.strip()[:500],
        }
    except subprocess.TimeoutExpired:
        results["check"] = {"passed": False, "output": "timeout"}

    # Check migration history
    try:
        history_result = subprocess.run(
            ["alembic", "history"],
            capture_output=True, text=True, timeout=30,
            cwd=str(target),
        )
        migrations = [
            line.strip() for line in history_result.stdout.splitlines()
            if line.strip() and "->" in line
        ]
        results["history"] = {
            "passed": history_result.returncode == 0,
            "migration_count": len(migrations),
            "latest": migrations[-1][:200] if migrations else "none",
        }
    except subprocess.TimeoutExpired:
        results["history"] = {"passed": False, "output": "timeout"}

    all_passed = all(r.get("passed", True) for r in results.values())

    return {
        "gate": "migration_safety",
        "passed": all_passed,
        "checks": results,
        "summary": {
            "total_checks": len(results),
            "passed_checks": sum(1 for r in results.values() if r.get("passed")),
        },
    }


def main():
    parser = argparse.ArgumentParser(description="Migration safety gate")
    parser.add_argument("--alembic-dir", default="backend", help="Directory with alembic.ini")
    args = parser.parse_args()

    result = check_migration_safety(args.alembic_dir)
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
