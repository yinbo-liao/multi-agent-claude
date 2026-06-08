"""GateHistory pattern analyzer.

Loads gate-history.json and detects recurring failure patterns,
correlates failures with task types, and surfaces actionable
improvement recommendations.

Architecture:
    GateHistoryAnalyzer
      ├── load() → history data from JSON
      ├── detect_patterns(min_frequency=3) → List[FailurePattern]
      ├── correlate_with_tasks(task_history) → correlation matrix
      ├── get_trend(days=7) → improving | stable | degrading
      └── generate_recommendations() → List[Recommendation]

Usage:
    from orchestrator.lib.gate_history import GateHistoryAnalyzer

    analyzer = GateHistoryAnalyzer()
    patterns = analyzer.detect_patterns(min_frequency=3)
    for p in patterns:
        print(f"{p.gate_id}: {p.frequency}x failures — {p.suggestion}")
"""

import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class FailurePattern:
    """A detected recurring gate failure pattern."""
    pattern_id: str
    gate_id: str
    gate_name: str = ""
    category: str = ""
    frequency: int = 0
    first_seen: str = ""
    last_seen: str = ""
    affected_targets: List[str] = field(default_factory=list)
    root_cause_hint: str = ""
    suggestion: str = ""
    auto_fix_applied: Optional[Dict] = None
    priority: int = 0  # 0=low, 1=medium, 2=high

    @property
    def needs_attention(self) -> bool:
        """Pattern needs immediate attention if frequency >= 3 and priority >= 2."""
        return self.frequency >= 3 and self.priority >= 2


@dataclass
class TrendAnalysis:
    """Gate pass rate trend over time."""
    direction: str  # "improving" | "stable" | "degrading"
    current_rate: float
    previous_rate: float
    change_pct: float
    period_days: int
    details: str = ""


class GateHistoryAnalyzer:
    """Analyzes gate execution history for pattern detection and trends.

    Reads gate-history.json and provides:
    - Recurring failure pattern detection
    - Trend analysis (improving/stable/degrading)
    - Actionable improvement recommendations
    """

    def __init__(self, memory_dir: Optional[str] = None):
        """Initialize the analyzer.

        Args:
            memory_dir: Path to memory directory. Defaults to .claude/memory.
        """
        self.memory_dir = Path(memory_dir) if memory_dir else Path(".claude/memory")
        self.history_file = self.memory_dir / "gate-history.json"
        self._data: Dict[str, Any] = {}
        self._loaded = False

    @property
    def data(self) -> Dict[str, Any]:
        """Return loaded history data, loading if needed."""
        if not self._loaded:
            self.load()
        return self._data

    def load(self) -> Dict[str, Any]:
        """Load gate history from JSON file.

        Returns:
            Parsed history dict. Empty dict if file missing or corrupt.
        """
        if not self.history_file.exists():
            self._data = {"patterns": [], "execution_log": [], "summary": {}}
            self._loaded = True
            return self._data

        try:
            with open(self.history_file, "r", encoding="utf-8") as f:
                self._data = json.load(f)
        except (json.JSONDecodeError, OSError):
            self._data = {"patterns": [], "execution_log": [], "summary": {}}

        self._loaded = True
        return self._data

    # ---- Pattern Detection ----

    def detect_patterns(self, min_frequency: int = 3) -> List[FailurePattern]:
        """Detect recurring failure patterns from execution log.

        Args:
            min_frequency: Minimum occurrences to qualify as a pattern.

        Returns:
            List of FailurePattern sorted by priority (highest first).
        """
        execution_log = self.data.get("execution_log", [])
        if not execution_log:
            return []

        # Count failures by gate_id
        failure_counts: Dict[str, Dict] = {}
        for entry in execution_log:
            for fg in entry.get("failed_gates", []):
                gid = fg.get("gate_id", "unknown")
                if gid not in failure_counts:
                    failure_counts[gid] = {
                        "count": 0,
                        "name": fg.get("name", gid),
                        "first_seen": entry.get("timestamp", ""),
                        "last_seen": entry.get("timestamp", ""),
                        "targets": set(),
                    }
                failure_counts[gid]["count"] += 1
                failure_counts[gid]["last_seen"] = entry.get("timestamp", "")
                target = entry.get("target", "all")
                failure_counts[gid]["targets"].add(target)

        # Filter to patterns meeting min_frequency
        patterns = []
        for gid, info in failure_counts.items():
            if info["count"] >= min_frequency:
                pattern = FailurePattern(
                    pattern_id="recurring-{}".format(gid.lower().replace(" ", "-")),
                    gate_id=gid,
                    gate_name=info["name"],
                    frequency=info["count"],
                    first_seen=info["first_seen"],
                    last_seen=info["last_seen"],
                    affected_targets=sorted(info["targets"]),
                    suggestion=self._get_fix_suggestion(gid, info["count"]),
                    priority=self._determine_priority(gid, info["count"]),
                )
                patterns.append(pattern)

        return sorted(patterns, key=lambda p: (-p.priority, -p.frequency))

    # ---- Trend Analysis ----

    def get_trend(self, days: int = 7) -> TrendAnalysis:
        """Calculate pass rate trend over recent period.

        Args:
            days: Number of days to analyze.

        Returns:
            TrendAnalysis with direction and metrics.
        """
        execution_log = self.data.get("execution_log", [])
        if not execution_log:
            return TrendAnalysis(
                direction="stable", current_rate=100.0, previous_rate=100.0,
                change_pct=0.0, period_days=days, details="No execution history",
            )

        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        mid = (datetime.now() - timedelta(days=days // 2)).isoformat()

        recent = [e for e in execution_log if e.get("timestamp", "") >= cutoff]
        first_half = [e for e in recent if e.get("timestamp", "") < mid]
        second_half = [e for e in recent if e.get("timestamp", "") >= mid]

        def calc_rate(entries):
            if not entries:
                return 100.0
            passed = sum(1 for e in entries if e.get("overall_status") == "PASSED")
            return (passed / len(entries)) * 100

        rate_first = calc_rate(first_half)
        rate_second = calc_rate(second_half)
        change = rate_second - rate_first

        if change > 5:
            direction = "improving"
            detail = "Pass rate increased by {:.1f}%".format(abs(change))
        elif change < -5:
            direction = "degrading"
            detail = "Pass rate decreased by {:.1f}%".format(abs(change))
        else:
            direction = "stable"
            detail = "Pass rate stable"

        return TrendAnalysis(
            direction=direction,
            current_rate=round(rate_second, 1),
            previous_rate=round(rate_first, 1),
            change_pct=round(change, 1),
            period_days=days,
            details=detail,
        )

    # ---- Recommendations ----

    def generate_recommendations(self) -> List[Dict[str, Any]]:
        """Generate actionable improvement recommendations.

        Combines pattern detection with trend analysis to produce
        prioritized improvement suggestions.

        Returns:
            List of recommendation dicts sorted by priority.
        """
        recommendations = []
        patterns = self.detect_patterns(min_frequency=3)
        trend = self.get_trend()

        # Pattern-based recommendations
        for pattern in patterns:
            recommendations.append({
                "type": "pattern_fix",
                "priority": pattern.priority,
                "gate_id": pattern.gate_id,
                "description": (
                    f"Gate '{pattern.gate_name}' has failed {pattern.frequency} times. "
                    f"{pattern.suggestion}"
                ),
                "action": "update_template" if "template" in pattern.suggestion.lower()
                          else "update_prompt" if "prompt" in pattern.suggestion.lower()
                          else "review_config",
                "auto_applicable": pattern.frequency >= 5,  # Auto-apply after 5 failures
            })

        # Trend-based recommendations
        if trend.direction == "degrading":
            recommendations.append({
                "type": "trend_alert",
                "priority": 2,
                "gate_id": "ALL",
                "description": (
                    f"Overall gate pass rate is DEGRADING: {trend.change_pct:+.1f}% "
                    f"over {trend.period_days}d. Review recent changes."
                ),
                "action": "review_recent_changes",
                "auto_applicable": False,
            })

        # Cost efficiency recommendation
        summary = self.data.get("summary", {})
        total_exec = summary.get("total_executions", 0)
        if total_exec > 50:
            pass_rate = summary.get("pass_rate", 100.0)
            if pass_rate > 95:
                recommendations.append({
                    "type": "cost_optimization",
                    "priority": 0,
                    "gate_id": "ALL",
                    "description": (
                        f"Gate pass rate is {pass_rate}% over {total_exec} executions. "
                        f"Consider reducing gate frequency for stable categories."
                    ),
                    "action": "adjust_gate_frequency",
                    "auto_applicable": False,
                })

        return sorted(recommendations, key=lambda r: -r["priority"])

    # ---- Summary ----

    def get_health_report(self) -> Dict[str, Any]:
        """Generate a comprehensive health report.

        Returns:
            Dict with patterns, trend, recommendations, and metrics.
        """
        patterns = self.detect_patterns()
        trend = self.get_trend()
        recommendations = self.generate_recommendations()
        summary = self.data.get("summary", {})

        return {
            "timestamp": datetime.now().isoformat(),
            "overview": {
                "total_executions": summary.get("total_executions", 0),
                "pass_rate": summary.get("pass_rate", 100.0),
                "trend": trend.direction,
                "trend_change_pct": trend.change_pct,
            },
            "patterns_detected": len(patterns),
            "patterns": [
                {
                    "gate_id": p.gate_id,
                    "frequency": p.frequency,
                    "priority": p.priority,
                    "suggestion": p.suggestion,
                }
                for p in patterns
            ],
            "recommendations": recommendations,
            "auto_improve_triggers": [
                r for r in recommendations if r.get("auto_applicable")
            ],
        }

    # ---- Helpers ----

    @staticmethod
    def _get_fix_suggestion(gate_id: str, frequency: int) -> str:
        """Generate a fix suggestion based on gate type and failure frequency."""
        suggestions = {
            "G-A1": "Add type hints to all functions. Run 'mypy --strict' locally.",
            "G-A2": "Run 'ruff check --fix' to auto-correct lint issues.",
            "G-B1": "Add tests for uncovered code paths. Focus on error scenarios.",
            "G-B2": "Fix failing tests. Debug with 'pytest -x --tb=long'.",
            "G-C1": "Address security findings. Upgrade vulnerable dependencies.",
            "G-C2": "Update packages with known vulnerabilities.",
            "G-C3": "Remove hardcoded secrets. Use environment variables.",
            "G-D1": "Reduce bundle size. Use code splitting and dynamic imports.",
            "G-E1": "Ensure migration downgrade() function works correctly.",
            "G-E2": "Run 'alembic upgrade head' to apply pending migrations.",
            "G-S1": "Fix OpenSpec validation errors. Check required sections.",
        }
        base = suggestions.get(gate_id, "Review gate configuration and fix underlying issues.")
        if frequency >= 5:
            base += " (HIGH FREQUENCY — consider updating spec templates or agent prompts.)"
        return base

    @staticmethod
    def _determine_priority(gate_id: str, frequency: int) -> int:
        """Determine priority: 0=low, 1=medium, 2=high."""
        # Security gates are always high priority
        if gate_id.startswith("G-C"):
            return 2
        # High frequency = higher priority
        if frequency >= 5:
            return 2
        if frequency >= 3:
            return 1
        return 0
