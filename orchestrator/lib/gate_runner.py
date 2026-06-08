"""Central quality gate execution engine.

Loads gate configurations, executes gate scripts with timeout handling,
collects structured results, and enforces fail-fast policies.
Integrates with the existing CostTracker, SecurityHook, and
gate-history.json memory system.

Architecture:
    GateRunner
      ├── load_config(gates.yaml) → List[GateConfig]
      ├── run_all(target, category=None) → GateReport
      ├── run_single(gate_config) → GateResult
      └── _generate_report() → GateReport (JSON-serializable)

Usage:
    from orchestrator.lib.gate_runner import GateRunner

    runner = GateRunner()
    report = runner.run_all("backend")
    if not report.all_passed:
        for rec in report.recommendations:
            print(f"[{rec['gate_id']}] {rec['suggestion']}")
"""

import json
import re
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml


# ------------------------------------------------------------------
# Enums and Data Classes
# ------------------------------------------------------------------

class GateStatus(Enum):
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    ERROR = "error"


@dataclass
class GateConfig:
    """Configuration for a single quality gate."""
    id: str
    name: str
    command: str
    category: str  # quality | testing | security | performance | database
    threshold: str = ""
    fail_fast: bool = False
    timeout: int = 120
    fix_suggestion: str = ""
    target: str = "all"  # backend | frontend | all
    priority: int = 0  # Lower = higher priority (0 = run first)
    depends_on: List[str] = field(default_factory=list)


@dataclass
class GateResult:
    """Result from executing a single gate."""
    gate_id: str
    name: str
    status: GateStatus
    duration_ms: int
    threshold: str
    actual: str
    category: str
    fix_suggestion: str = ""
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GateReport:
    """Aggregate report from running multiple gates."""
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    target: str = ""
    summary: Dict[str, Any] = field(default_factory=dict)
    results: List[Dict[str, Any]] = field(default_factory=list)
    recommendations: List[Dict[str, str]] = field(default_factory=list)

    @property
    def all_passed(self) -> bool:
        return self.summary.get("failed", 0) == 0 and self.summary.get("errors", 0) == 0

    @property
    def pass_rate(self) -> float:
        total = self.summary.get("total", 0)
        passed = self.summary.get("passed", 0)
        return (passed / total * 100) if total > 0 else 0.0


# ------------------------------------------------------------------
# Gate Runner Engine
# ------------------------------------------------------------------

class GateRunner:
    """Central engine for executing quality gates.

    Loads gate definitions from YAML config, executes them with
    timeout protection, and produces structured reports. Integrates
    with gate-history.json for pattern detection.
    """

    # Known measurement extraction patterns
    _COVERAGE_PATTERN = re.compile(r"(\d+\.?\d*)\s*%")
    _TIME_PATTERN = re.compile(r"(\d+\.?\d*)\s*(ms|ms\b|seconds?)")
    _SIZE_PATTERN = re.compile(r"(\d+\.?\d*)\s*(KB|MB|bytes)")
    _COUNT_PATTERN = re.compile(r"(\d+)\s*(error|issue|warning|violation)s?")

    def __init__(
        self,
        config_path: Optional[str] = None,
        memory_dir: Optional[str] = None,
    ):
        """Initialize the gate runner.

        Args:
            config_path: Path to gates.yaml. Defaults to .claude/config/gates.yaml.
            memory_dir: Path to memory directory for history logging.
        """
        self.config_path = Path(config_path) if config_path else Path(".claude/config/gates.yaml")
        self.memory_dir = Path(memory_dir) if memory_dir else Path(".claude/memory")
        self._configs: List[GateConfig] = []
        self._results: List[GateResult] = []
        self._load_config()

    def _load_config(self) -> None:
        """Load gate configurations from YAML file."""
        if not self.config_path.exists():
            self._configs = []
            return

        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
        except (yaml.YAMLError, OSError):
            self._configs = []
            return

        gates = data.get("gates", [])
        if not isinstance(gates, list):
            self._configs = []
            return

        for gate in gates:
            if not isinstance(gate, dict):
                continue
            self._configs.append(GateConfig(
                id=gate.get("id", ""),
                name=gate.get("name", "Unnamed Gate"),
                command=gate.get("command", ""),
                category=gate.get("category", "quality"),
                threshold=gate.get("threshold", ""),
                fail_fast=gate.get("fail_fast", False),
                timeout=gate.get("timeout", 120),
                fix_suggestion=gate.get("fix_suggestion", ""),
                target=gate.get("target", "all"),
                priority=gate.get("priority", 0),
                depends_on=gate.get("depends_on", []),
            ))

        # Sort by priority (lowest first)
        self._configs.sort(key=lambda g: g.priority)

    @property
    def configs(self) -> List[GateConfig]:
        """Return a copy of loaded gate configs."""
        return list(self._configs)

    # ---- Execution ----

    def run_all(
        self,
        target: str = "all",
        category: Optional[str] = None,
        fail_fast: bool = False,
    ) -> GateReport:
        """Run all gates for a given target and optional category.

        Args:
            target: Target layer (backend, frontend, all).
            category: Optional gate category filter.
            fail_fast: If True, stop on first failure.

        Returns:
            GateReport with aggregated results.
        """
        self._results = []

        # Filter gates by target and category
        gates = [
            g for g in self._configs
            if g.target in (target, "all")
            and (category is None or g.category == category)
        ]

        # Sort by priority
        gates.sort(key=lambda g: g.priority)

        for gate in gates:
            result = self.run_single(gate)
            self._results.append(result)

            if fail_fast or gate.fail_fast:
                if result.status in (GateStatus.FAILED, GateStatus.ERROR):
                    # Mark remaining gates as skipped
                    remaining = [g for g in gates if g.id not in {r.gate_id for r in self._results}]
                    for rg in remaining:
                        self._results.append(GateResult(
                            gate_id=rg.id, name=rg.name,
                            status=GateStatus.SKIPPED,
                            duration_ms=0, threshold=rg.threshold,
                            actual="skipped (fail-fast)",
                            category=rg.category,
                            fix_suggestion="Gate skipped due to prior failure",
                        ))
                    break

        report = self._generate_report(target)
        self._log_to_history(report)
        return report

    def run_single(self, gate: GateConfig) -> GateResult:
        """Execute a single gate.

        Args:
            gate: GateConfig to execute.

        Returns:
            GateResult with status, duration, and details.
        """
        start = time.time()

        try:
            proc = subprocess.run(
                gate.command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=gate.timeout,
                cwd=Path.cwd(),
            )

            duration_ms = int((time.time() - start) * 1000)

            if proc.returncode == 0:
                actual = self._parse_actual(proc.stdout, gate)
                return GateResult(
                    gate_id=gate.id, name=gate.name,
                    status=GateStatus.PASSED,
                    duration_ms=duration_ms,
                    threshold=gate.threshold,
                    actual=actual,
                    category=gate.category,
                    fix_suggestion=gate.fix_suggestion,
                    details={"stdout": proc.stdout[:2000], "stderr": proc.stderr[:500]},
                )
            else:
                actual = self._parse_actual(proc.stdout, gate)
                return GateResult(
                    gate_id=gate.id, name=gate.name,
                    status=GateStatus.FAILED,
                    duration_ms=duration_ms,
                    threshold=gate.threshold,
                    actual=actual or "failed (exit {})".format(proc.returncode),
                    category=gate.category,
                    fix_suggestion=gate.fix_suggestion,
                    details={
                        "exit_code": proc.returncode,
                        "stdout": proc.stdout[:2000],
                        "stderr": proc.stderr[:2000],
                    },
                )

        except subprocess.TimeoutExpired:
            duration_ms = gate.timeout * 1000
            return GateResult(
                gate_id=gate.id, name=gate.name,
                status=GateStatus.ERROR,
                duration_ms=duration_ms,
                threshold=gate.threshold,
                actual="timeout ({}s)".format(gate.timeout),
                category=gate.category,
                fix_suggestion="Check for infinite loops, reduce scope, or increase timeout",
                details={"error": "Gate execution timed out after {} seconds".format(gate.timeout)},
            )
        except Exception as e:
            duration_ms = int((time.time() - start) * 1000)
            return GateResult(
                gate_id=gate.id, name=gate.name,
                status=GateStatus.ERROR,
                duration_ms=duration_ms,
                threshold=gate.threshold,
                actual="error",
                category=gate.category,
                fix_suggestion="Check gate configuration and dependencies",
                details={"error": str(e)},
            )

    def run_category(self, category: str, target: str = "all") -> GateReport:
        """Run all gates in a specific category.

        Args:
            category: Gate category (quality, testing, security, performance, database).
            target: Target layer filter.

        Returns:
            GateReport for the category.
        """
        return self.run_all(target=target, category=category)

    # ---- Report Generation ----

    def _generate_report(self, target: str) -> GateReport:
        """Generate a structured report from collected results."""
        total = len(self._results)
        passed = sum(1 for r in self._results if r.status == GateStatus.PASSED)
        failed = sum(1 for r in self._results if r.status == GateStatus.FAILED)
        errors = sum(1 for r in self._results if r.status == GateStatus.ERROR)
        skipped = sum(1 for r in self._results if r.status == GateStatus.SKIPPED)

        by_category: Dict[str, Dict[str, int]] = {}
        for r in self._results:
            cat = r.category
            if cat not in by_category:
                by_category[cat] = {"total": 0, "passed": 0, "failed": 0, "errors": 0}
            by_category[cat]["total"] += 1
            if r.status == GateStatus.PASSED:
                by_category[cat]["passed"] += 1
            elif r.status == GateStatus.FAILED:
                by_category[cat]["failed"] += 1
            else:
                by_category[cat]["errors"] += 1

        total_duration_ms = sum(r.duration_ms for r in self._results)

        return GateReport(
            timestamp=datetime.now().isoformat(),
            target=target,
            summary={
                "total": total,
                "passed": passed,
                "failed": failed,
                "errors": errors,
                "skipped": skipped,
                "success_rate": round((passed / total * 100) if total > 0 else 0, 1),
                "total_duration_ms": total_duration_ms,
                "total_duration_seconds": round(total_duration_ms / 1000, 1),
                "overall_status": "PASSED" if failed == 0 and errors == 0 else "FAILED",
            },
            results=[
                {
                    "gate_id": r.gate_id,
                    "name": r.name,
                    "status": r.status.value,
                    "category": r.category,
                    "duration_ms": r.duration_ms,
                    "threshold": r.threshold,
                    "actual": r.actual,
                    "details": r.details,
                }
                for r in self._results
            ],
            recommendations=[
                {
                    "gate_id": r.gate_id,
                    "name": r.name,
                    "category": r.category,
                    "suggestion": r.fix_suggestion,
                    "actual": r.actual,
                }
                for r in self._results
                if r.status in (GateStatus.FAILED, GateStatus.ERROR)
            ],
        )

    def _parse_actual(self, stdout: str, gate: GateConfig) -> str:
        """Try to extract a meaningful actual value from gate output.

        Attempts to parse JSON first, then falls back to pattern matching
        for common measurement formats (coverage %, time, size, counts).
        """
        if not stdout:
            return "no output"

        # Try JSON
        try:
            data = json.loads(stdout.strip())
            if isinstance(data, dict):
                # Common keys in gate output
                for key in ("actual", "coverage", "percent_covered", "total_percent"):
                    if key in data:
                        val = data[key]
                        if isinstance(val, (int, float)):
                            return "{}%".format(round(val, 1))
                        return str(val)
                # Check passed/failed
                if "passed" in data:
                    return "passed" if data["passed"] else "failed"
                if "gate" in data and "actual" in data:
                    return str(data["actual"])
                return json.dumps(data)
        except (json.JSONDecodeError, ValueError):
            pass

        # Pattern matching
        stripped = stdout.strip()

        match = self._COVERAGE_PATTERN.search(stripped)
        if match:
            return "{}%".format(match.group(1))

        match = self._TIME_PATTERN.search(stripped)
        if match:
            return "{} {}".format(match.group(1), match.group(2))

        match = self._SIZE_PATTERN.search(stripped)
        if match:
            return "{} {}".format(match.group(1), match.group(2))

        match = self._COUNT_PATTERN.search(stripped)
        if match:
            return "{} {}".format(match.group(1), match.group(2))

        # Fallback: first non-empty line, truncated
        lines = [l for l in stripped.splitlines() if l.strip()]
        if lines:
            return lines[0][:200]
        return "ok"

    # ---- History Logging ----

    def _log_to_history(self, report: GateReport) -> None:
        """Log gate execution results to gate-history.json for pattern detection."""
        if not self.memory_dir.exists():
            return

        history_file = self.memory_dir / "gate-history.json"
        try:
            if history_file.exists():
                with open(history_file, "r", encoding="utf-8") as f:
                    history = json.load(f)
            else:
                history = {
                    "patterns": [], "execution_log": [],
                    "thresholds": {
                        "auto_improve_trigger_count": 3,
                        "pattern_detection_min_frequency": 3,
                        "max_history_entries": 500,
                    },
                    "summary": {},
                }

            # Ensure required keys exist
            history.setdefault("patterns", [])
            history.setdefault("thresholds", {
                "auto_improve_trigger_count": 3,
                "pattern_detection_min_frequency": 3,
                "max_history_entries": 500,
            })
            history.setdefault("summary", {})
        except (json.JSONDecodeError, OSError):
            history = {
                "patterns": [], "execution_log": [],
                "thresholds": {
                    "auto_improve_trigger_count": 3,
                    "pattern_detection_min_frequency": 3,
                    "max_history_entries": 500,
                },
                "summary": {},
            }

        # Append to execution log
        log_entry = {
            "timestamp": report.timestamp,
            "target": report.target,
            "total": report.summary["total"],
            "passed": report.summary["passed"],
            "failed": report.summary["failed"],
            "overall_status": report.summary["overall_status"],
            "failed_gates": [
                {"gate_id": r["gate_id"], "name": r["name"]}
                for r in report.results
                if r["status"] == "failed"
            ],
        }
        history.setdefault("execution_log", []).append(log_entry)

        # Trim log if too large
        max_entries = history.get("thresholds", {}).get("max_history_entries", 500)
        if len(history["execution_log"]) > max_entries:
            history["execution_log"] = history["execution_log"][-max_entries:]

        # Update summary
        total_exec = len(history["execution_log"])
        total_passed = sum(1 for e in history["execution_log"] if e["overall_status"] == "PASSED")
        history["summary"] = {
            "total_executions": total_exec,
            "total_passed": total_passed,
            "total_failed": total_exec - total_passed,
            "pass_rate": round((total_passed / total_exec * 100) if total_exec > 0 else 0, 1),
            "last_execution": report.timestamp,
        }

        try:
            with open(history_file, "w", encoding="utf-8") as f:
                json.dump(history, f, indent=2)
        except OSError:
            pass  # Non-critical: logging failure shouldn't block

    # ---- Statistics ----

    def get_failure_patterns(self) -> List[Dict[str, Any]]:
        """Analyze gate history for recurring failure patterns.

        Returns:
            List of pattern dicts with gate_id, frequency, and suggestion.
        """
        history_file = self.memory_dir / "gate-history.json"
        if not history_file.exists():
            return []

        try:
            with open(history_file, "r", encoding="utf-8") as f:
                history = json.load(f)
        except (json.JSONDecodeError, OSError):
            return []

        # Count failures by gate_id
        failure_counts: Dict[str, int] = {}
        for entry in history.get("execution_log", []):
            for fg in entry.get("failed_gates", []):
                gid = fg["gate_id"]
                failure_counts[gid] = failure_counts.get(gid, 0) + 1

        # Find config for each gate to get fix suggestions
        patterns = []
        for gid, count in failure_counts.items():
            if count >= 3:  # Threshold for pattern detection
                config = next((g for g in self._configs if g.id == gid), None)
                patterns.append({
                    "pattern_id": "recurring-{}".format(gid.lower()),
                    "gate_id": gid,
                    "frequency": count,
                    "suggestion": config.fix_suggestion if config else "Review gate configuration",
                    "auto_improve_trigger": count >= history.get("thresholds", {}).get(
                        "auto_improve_trigger_count", 3
                    ),
                })

        return sorted(patterns, key=lambda p: p["frequency"], reverse=True)


# ------------------------------------------------------------------
# Convenience Functions
# ------------------------------------------------------------------

def quick_gate_check(gate_type: str, target: str = "backend") -> Dict[str, Any]:
    """Run a quick gate check and return summary dict.

    Args:
        gate_type: Gate category or 'all'.
        target: Target layer.

    Returns:
        Dict with 'passed', 'summary', and 'recommendations'.
    """
    runner = GateRunner()
    if gate_type == "all":
        report = runner.run_all(target=target)
    else:
        report = runner.run_category(gate_type, target=target)

    return {
        "passed": report.all_passed,
        "summary": report.summary,
        "recommendations": report.recommendations,
    }
