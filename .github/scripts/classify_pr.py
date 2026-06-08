#!/usr/bin/env python3
"""PR change classifier for hybrid multi-agent routing.

Analyzes git diff between base and head branches, classifies each
changed file by type and sensitivity, and recommends routing
(STRATEGIC/TACTICAL/REASONING) with cost estimation.

Usage:
    python .github/scripts/classify_pr.py --base origin/main --head HEAD
    python .github/scripts/classify_pr.py --base main --head feature-branch --output report.json
"""

import argparse
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# Ensure project root is importable
_project_root = Path(__file__).resolve().parent.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from orchestrator.lib.task_classifier import TaskClassifier, ClassificationResult


# File classification rules
STRATEGIC_FILE_PATTERNS = [
    "auth/", "security/", "crypto/", "middleware/",
    ".env", "credentials", "secrets",
    "prisma/migrations/", "alembic/versions/",
    "config/",  # Infrastructure config
]

TACTICAL_FILE_PATTERNS = [
    "components/", "utils/", "helpers/",
    "tests/", "test_", "_test.", ".spec.",
    "README.md", "CHANGELOG.md", ".md",
    "routes/", "endpoints/",
]

REASONING_FILE_PATTERNS = [
    "specs/", "templates/",
    "architecture/", "design/",
    ".claude/agents/", ".claude/skills/",
]

# Cost estimation per file type
COST_PER_FILE = {
    "strategic": 0.45,  # Claude Sonnet
    "tactical": 0.03,   # DeepSeek Flash
    "reasoning": 0.17,  # Resonix (projected)
}


def get_changed_files(base: str, head: str) -> List[Tuple[str, str]]:
    """Get list of changed files with change type.

    Args:
        base: Base branch/ref.
        head: Head branch/ref.

    Returns:
        List of (status, filepath) tuples.
    """
    try:
        result = subprocess.run(
            ["git", "diff", "--name-status", base, head],
            capture_output=True, text=True, timeout=30,
            cwd=str(_project_root),
        )
        if result.returncode != 0:
            # Try as refs
            result = subprocess.run(
                ["git", "diff", "--name-status", f"{base}...{head}"],
                capture_output=True, text=True, timeout=30,
                cwd=str(_project_root),
            )

        files = []
        for line in (result.stdout or "").splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split("\t", 1)
            if len(parts) == 2:
                files.append((parts[0], parts[1]))
            else:
                files.append(("M", parts[0]))
        return files
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return []


def get_file_diff(filepath: str) -> str:
    """Get the diff content for a specific file.

    Args:
        filepath: Path to the changed file.

    Returns:
        Diff content as string.
    """
    try:
        result = subprocess.run(
            ["git", "diff", "HEAD", "--", filepath],
            capture_output=True, text=True, timeout=10,
            cwd=str(_project_root),
        )
        return result.stdout or ""
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return ""


def classify_file(filepath: str, status: str) -> Dict[str, Any]:
    """Classify a single changed file.

    Args:
        filepath: Path to the changed file.
        status: Git status (A=added, M=modified, D=deleted, R=renamed).

    Returns:
        Classification dict with category, confidence, and rationale.
    """
    file_lower = filepath.lower()

    # Check strategic patterns
    for pattern in STRATEGIC_FILE_PATTERNS:
        if pattern.lower() in file_lower:
            return {
                "file": filepath,
                "status": status,
                "classification": "STRATEGIC",
                "confidence": 0.9,
                "rationale": f"File matches strategic pattern: {pattern}",
            }

    # Check reasoning patterns
    for pattern in REASONING_FILE_PATTERNS:
        if pattern.lower() in file_lower:
            return {
                "file": filepath,
                "status": status,
                "classification": "REASONING",
                "confidence": 0.8,
                "rationale": f"File matches reasoning pattern: {pattern}",
            }

    # Check tactical patterns
    for pattern in TACTICAL_FILE_PATTERNS:
        if pattern.lower() in file_lower:
            return {
                "file": filepath,
                "status": status,
                "classification": "TACTICAL",
                "confidence": 0.7,
                "rationale": f"File matches tactical pattern: {pattern}",
            }

    # Check diff content for deeper classification
    diff = get_file_diff(filepath)
    if diff:
        classifier = TaskClassifier()
        # Extract function/class names from diff for better classification
        added_lines = [l for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++")]
        added_content = " ".join(added_lines)[:500]
        if added_content:
            result = classifier.classify(added_content, target_files=[filepath])
            return {
                "file": filepath,
                "status": status,
                "classification": result.classification,
                "confidence": result.confidence,
                "rationale": "Content-based classification",
            }

    # Default: TACTICAL for most implementation files
    return {
        "file": filepath,
        "status": status,
        "classification": "TACTICAL",
        "confidence": 0.5,
        "rationale": "Default implementation file",
    }


def generate_summary(classifications: List[Dict]) -> Dict[str, Any]:
    """Generate classification summary.

    Args:
        classifications: List of file classification dicts.

    Returns:
        Summary dict with counts, cost estimate, and recommendations.
    """
    by_category = defaultdict(int)
    by_status = defaultdict(int)
    total_files = len(classifications)
    total_complexity = 0.0
    estimated_cost = 0.0

    for c in classifications:
        cat = c["classification"]
        by_category[cat] += 1
        by_status[c["status"]] += 1
        estimated_cost += COST_PER_FILE.get(cat.lower(), 0.03)
        total_complexity += c.get("complexity", 0.0)

    strategic = by_category.get("STRATEGIC", 0)
    tactical = by_category.get("TACTICAL", 0)
    reasoning = by_category.get("REASONING", 0)

    # Determine reviewer routing
    if strategic > 0:
        reviewer = "Opus (Claude) — STRATEGIC files require thorough review"
    elif reasoning > 0:
        reviewer = "Sonnet (Claude) — REASONING files need architectural context"
    else:
        reviewer = "Sonnet (Claude) — TACTICAL-only PR, standard review"

    return {
        "summary": {
            "total_files": total_files,
            "strategic_count": strategic,
            "tactical_count": tactical,
            "reasoning_count": reasoning,
            "added": by_status.get("A", 0),
            "modified": by_status.get("M", 0),
            "deleted": by_status.get("D", 0),
            "estimated_cost_usd": round(estimated_cost, 4),
            "avg_complexity": round(total_complexity / max(total_files, 1), 2),
            "recommended_reviewer": reviewer,
        },
        "files": [
            {
                "file": c["file"],
                "status": c["status"],
                "classification": c["classification"],
                "confidence": c["confidence"],
                "rationale": c["rationale"],
            }
            for c in classifications
        ],
        "recommendations": {
            "strategic_files": [
                c["file"] for c in classifications
                if c["classification"] == "STRATEGIC"
            ],
            "tactical_files": [
                c["file"] for c in classifications
                if c["classification"] == "TACTICAL"
            ],
            "reasoning_files": [
                c["file"] for c in classifications
                if c["classification"] == "REASONING"
            ],
        },
    }


def main():
    parser = argparse.ArgumentParser(
        description="Classify PR changes for hybrid multi-agent routing"
    )
    parser.add_argument("--base", required=True, help="Base branch/ref")
    parser.add_argument("--head", default="HEAD", help="Head branch/ref")
    parser.add_argument("--output", "-o", default="pr-classification.json",
                       help="Output JSON file path")
    args = parser.parse_args()

    print(f"Analyzing changes: {args.base}...{args.head}")

    files = get_changed_files(args.base, args.head)
    if not files:
        print("No changed files found.")
        report = generate_summary([])
        report["error"] = "No files to analyze — check refs"
        with open(args.output, "w") as f:
            json.dump(report, f, indent=2)
        return 0

    print(f"Found {len(files)} changed files")

    classifications = []
    for status, filepath in files:
        result = classify_file(filepath, status)
        classifications.append(result)

    report = generate_summary(classifications)
    s = report["summary"]
    print(f"\nClassification Summary:")
    print(f"  STRATEGIC:  {s['strategic_count']} files → Claude review required")
    print(f"  TACTICAL:   {s['tactical_count']} files → DeepSeek eligible")
    print(f"  REASONING:  {s['reasoning_count']} files → Resonix eligible")
    print(f"  Estimated cost: ${s['estimated_cost_usd']}")
    print(f"  Reviewer: {s['recommended_reviewer']}")

    with open(args.output, "w") as f:
        json.dump(report, f, indent=2)
    print(f"\nReport saved to: {args.output}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
