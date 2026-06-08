#!/usr/bin/env python3
""".claude/gates/coverage_gate.py — Backend test coverage validation.

Runs pytest with coverage and reports results as structured JSON.
Exits 0 if coverage >= threshold, 1 otherwise.

Usage:
    python .claude/gates/coverage_gate.py --threshold 85 --path src/
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path


def run_coverage(threshold: float = 85.0, path: str = "src") -> dict:
    """Run pytest with coverage and return structured results.

    Args:
        threshold: Minimum acceptable coverage percentage.
        path: Source path to measure coverage for.

    Returns:
        Dict with gate, passed, threshold, actual, and file-level details.
    """
    project_root = Path(__file__).resolve().parent.parent.parent
    source_path = project_root / path

    if not source_path.exists():
        return {
            "gate": "coverage",
            "passed": False,
            "threshold": threshold,
            "actual": 0.0,
            "error": "Source path not found: {}".format(source_path),
        }

    try:
        result = subprocess.run(
            [
                sys.executable, "-m", "pytest",
                "--cov={}".format(path),
                "--cov-report=term",
                "--cov-report=json",
                "--cov-fail-under={}".format(int(threshold)),
                "tests/",
            ],
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(project_root),
        )
    except subprocess.TimeoutExpired:
        return {
            "gate": "coverage",
            "passed": False,
            "threshold": threshold,
            "actual": 0.0,
            "error": "Coverage run timed out (>300s)",
        }

    # Parse coverage.json if available
    coverage_file = project_root / "coverage.json"
    actual = 0.0
    files_below = []

    if coverage_file.exists():
        try:
            with open(coverage_file, "r") as f:
                data = json.load(f)
            totals = data.get("totals", {})
            actual = round(totals.get("percent_covered", 0.0), 2)

            # Collect files below threshold
            for filepath, file_data in data.get("files", {}).items():
                pct = round(file_data.get("summary", {}).get("percent_covered", 100.0), 2)
                if pct < threshold:
                    files_below.append({
                        "file": filepath,
                        "coverage": pct,
                        "missing_lines": file_data.get("missing_lines", []),
                    })
        except (json.JSONDecodeError, KeyError):
            pass

    # Also try to extract from stdout
    if actual == 0.0:
        for line in (result.stdout or "").splitlines() + (result.stderr or "").splitlines():
            if "TOTAL" in line and "%" in line:
                parts = line.split()
                for p in parts:
                    if "%" in p:
                        try:
                            actual = float(p.replace("%", ""))
                        except ValueError:
                            pass

    passed = actual >= threshold

    return {
        "gate": "coverage",
        "passed": passed,
        "threshold": threshold,
        "actual": actual,
        "exit_code": result.returncode,
        "files_below_threshold": files_below,
        "tests_passed": result.returncode == 0 if not files_below else True,
    }


def main():
    parser = argparse.ArgumentParser(description="Backend test coverage gate")
    parser.add_argument("--threshold", type=float, default=85.0,
                       help="Coverage threshold percentage (default: 85)")
    parser.add_argument("--path", default="src",
                       help="Source path to measure coverage for (default: src)")
    args = parser.parse_args()

    result = run_coverage(args.threshold, args.path)
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
