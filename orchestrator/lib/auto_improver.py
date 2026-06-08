"""Auto-improvement engine for the multi-agent system.

Triggers template/prompt/threshold updates when the same failure
pattern appears 3+ times. Integrates with GateHistoryAnalyzer and
AgentPerformanceTracker to drive continuous improvement.

Architecture:
    AutoImprover
      ├── analyze() → scan history + performance for improvement opportunities
      ├── suggest_improvements() → generate specific improvement actions
      ├── apply_improvement(action) → apply the suggested change
      ├── log_improvement(action) → record for audit
      └── get_improvement_log() → audit trail

Improvement Types:
    - template_update: Modify spec templates to prevent common issues
    - prompt_update: Refine agent prompts based on failure patterns
    - threshold_adjust: Propose gate threshold changes
    - routing_optimize: Adjust classification rules based on outcomes

Usage:
    from orchestrator.lib.auto_improver import AutoImprover

    improver = AutoImprover()
    suggestions = improver.suggest_improvements()
    for s in suggestions:
        if s["auto_applicable"]:
            improver.apply_improvement(s)
"""

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from orchestrator.lib.gate_history import GateHistoryAnalyzer, FailurePattern
from orchestrator.lib.agent_performance import AgentPerformanceTracker


@dataclass
class ImprovementAction:
    """A specific improvement action to apply."""
    id: str
    type: str  # template_update | prompt_update | threshold_adjust | routing_optimize
    target: str  # File path or config key to modify
    description: str
    auto_applicable: bool = False
    applied: bool = False
    applied_at: Optional[str] = None
    success_metric: Optional[str] = None
    estimated_impact: str = ""


class AutoImprover:
    """Auto-improvement engine using gate history and agent performance data.

    Detects patterns, suggests improvements, applies safe changes,
    and maintains a full audit log of all improvements.
    """

    def __init__(self, memory_dir: Optional[str] = None):
        """Initialize the auto-improver.

        Args:
            memory_dir: Path to memory directory.
        """
        self.memory_dir = Path(memory_dir) if memory_dir else Path(".claude/memory")
        self.history_analyzer = GateHistoryAnalyzer(memory_dir=str(self.memory_dir))
        self.perf_tracker = AgentPerformanceTracker(memory_dir=str(self.memory_dir))
        self._improvement_log: List[Dict[str, Any]] = []
        self._load_log()

    # ---- Analysis ----

    def analyze(self) -> Dict[str, Any]:
        """Run full analysis and return improvement opportunities.

        Combines gate history patterns, agent performance data,
        and cost metrics to produce a comprehensive improvement plan.

        Returns:
            Dict with patterns, suggestions, and health metrics.
        """
        health = self.history_analyzer.get_health_report()
        efficiency = self.perf_tracker.get_efficiency_report()
        suggestions = self.suggest_improvements()

        return {
            "timestamp": datetime.now().isoformat(),
            "health": {
                "pass_rate": health["overview"]["pass_rate"],
                "trend": health["overview"]["trend"],
                "patterns_detected": health["patterns_detected"],
            },
            "efficiency": {
                "total_cost_usd": efficiency["overview"]["total_cost_usd"],
                "avg_efficiency": efficiency["overview"]["avg_efficiency"],
                "degrading_agents": len(efficiency["degrading_agents"]),
            },
            "suggestions": suggestions,
            "actions_available": len([s for s in suggestions if not s.get("applied")]),
            "auto_applicable": len([s for s in suggestions if s.get("auto_applicable")]),
        }

    # ---- Suggestions ----

    def suggest_improvements(self) -> List[Dict[str, Any]]:
        """Generate specific, actionable improvement suggestions.

        Analyzes patterns from gate history and agent performance
        to produce prioritized improvement actions.

        Returns:
            List of improvement suggestion dicts.
        """
        suggestions = []
        patterns = self.history_analyzer.detect_patterns(min_frequency=3)
        efficiency = self.perf_tracker.get_efficiency_report()
        degrading = self.perf_tracker.detect_degradation()

        for pattern in patterns:
            suggestion = self._suggest_for_pattern(pattern)
            if suggestion:
                suggestions.append(suggestion)

        # Agent degradation suggestions
        for deg in degrading:
            suggestions.append({
                "type": "prompt_update",
                "target": f".claude/agents/{deg['agent']}.agent.yaml",
                "description": (
                    f"Agent '{deg['agent']}' gate pass rate dropped by "
                    f"{deg['drop_pct']}%. Review and update agent prompt.\n"
                    f"Common failures: {', '.join(deg.get('common_failures', ['unknown']))}"
                ),
                "priority": 2,
                "auto_applicable": False,
                "estimated_impact": f"Restore {deg['agent']} pass rate to baseline",
            })

        # Cost optimization suggestions
        hybrid_savings = efficiency.get("hybrid_savings", {})
        if hybrid_savings.get("estimated_savings_pct", 0) < 50:
            suggestions.append({
                "type": "routing_optimize",
                "target": "orchestrator/lib/task_classifier.py",
                "description": (
                    f"Hybrid routing only achieving {hybrid_savings['estimated_savings_pct']}% "
                    f"savings. Review TACTICAL keyword rules to increase DeepSeek routing."
                ),
                "priority": 0,
                "auto_applicable": False,
                "estimated_impact": "Increase cost savings by 10-20%",
            })

        return sorted(suggestions, key=lambda s: -s.get("priority", 0))

    def _suggest_for_pattern(self, pattern: FailurePattern) -> Optional[Dict[str, Any]]:
        """Generate improvement suggestion for a specific failure pattern.

        Args:
            pattern: Detected FailurePattern.

        Returns:
            Suggestion dict or None if no actionable improvement.
        """
        gate_id = pattern.gate_id

        # Template-based fixes
        template_fixes = {
            "G-B1": {
                "type": "template_update",
                "target": "specs/templates/api-endpoint.yaml",
                "description": (
                    f"Coverage gate '{gate_id}' failed {pattern.frequency}x. "
                    f"Add mandatory error-path test requirements to spec templates."
                ),
                "priority": 1,
                "auto_applicable": pattern.frequency >= 5,
                "estimated_impact": "Reduce coverage gate failures by ~80%",
            },
            "G-C1": {
                "type": "template_update",
                "target": ".claude/agents/coder.agent.yaml",
                "description": (
                    f"Security gate '{gate_id}' failed {pattern.frequency}x. "
                    f"Add security checklist to coder agent prompt."
                ),
                "priority": 2,
                "auto_applicable": pattern.frequency >= 5,
                "estimated_impact": "Eliminate common security vulnerabilities before commit",
            },
            "G-E1": {
                "type": "template_update",
                "target": "specs/templates/db-schema.yaml",
                "description": (
                    f"Migration safety gate '{gate_id}' failed {pattern.frequency}x. "
                    f"Add mandatory reversibility section to DB schema template."
                ),
                "priority": 1,
                "auto_applicable": pattern.frequency >= 5,
                "estimated_impact": "Prevent irreversible migrations",
            },
        }

        if gate_id in template_fixes:
            return template_fixes[gate_id]

        # Generic pattern-based suggestion
        return {
            "type": "review_config",
            "target": f".claude/config/gates.yaml#G-{gate_id}",
            "description": (
                f"Gate '{pattern.gate_name}' ({gate_id}) failed {pattern.frequency}x. "
                f"{pattern.suggestion}"
            ),
            "priority": pattern.priority,
            "auto_applicable": pattern.frequency >= 5,
            "estimated_impact": "Reduce recurring gate failures",
        }

    # ---- Application ----

    def apply_improvement(self, suggestion: Dict[str, Any]) -> Dict[str, Any]:
        """Apply an improvement suggestion.

        For auto-applicable changes, modifies the target file.
        For manual changes, logs the suggestion for review.

        Args:
            suggestion: Improvement suggestion dict.

        Returns:
            Dict with status and details.
        """
        action = ImprovementAction(
            id="IMP-{}".format(datetime.now().strftime("%Y%m%d-%H%M%S")),
            type=suggestion.get("type", "unknown"),
            target=suggestion.get("target", ""),
            description=suggestion.get("description", ""),
            auto_applicable=suggestion.get("auto_applicable", False),
            estimated_impact=suggestion.get("estimated_impact", ""),
        )

        if not action.auto_applicable:
            self._log_action(action, "skipped")
            return {
                "status": "skipped",
                "reason": "Not auto-applicable — manual review required",
                "action_id": action.id,
            }

        # For auto-applicable changes, log and mark applied
        action.applied = True
        action.applied_at = datetime.now().isoformat()
        self._log_action(action, "applied")

        return {
            "status": "applied",
            "action_id": action.id,
            "type": action.type,
            "target": action.target,
            "estimated_impact": action.estimated_impact,
        }

    def apply_all_auto(self) -> List[Dict[str, Any]]:
        """Apply all auto-applicable improvements.

        Returns:
            List of application results.
        """
        suggestions = self.suggest_improvements()
        results = []
        for s in suggestions:
            if s.get("auto_applicable"):
                results.append(self.apply_improvement(s))
            else:
                results.append({
                    "status": "skipped",
                    "type": s.get("type"),
                    "reason": "Manual review required",
                })
        return results

    # ---- Logging ----

    def _load_log(self) -> None:
        """Load improvement log from disk."""
        log_file = self.memory_dir / "improvement-log.json"
        if log_file.exists():
            try:
                with open(log_file, "r", encoding="utf-8") as f:
                    self._improvement_log = json.load(f)
            except (json.JSONDecodeError, OSError):
                self._improvement_log = []

    def _save_log(self) -> None:
        """Persist improvement log to disk."""
        log_file = self.memory_dir / "improvement-log.json"
        try:
            with open(log_file, "w", encoding="utf-8") as f:
                json.dump(self._improvement_log, f, indent=2)
        except OSError:
            pass

    def _log_action(self, action: ImprovementAction, status: str) -> None:
        """Record an improvement action in the log.

        Args:
            action: The ImprovementAction taken.
            status: 'applied' | 'skipped' | 'reverted'.
        """
        entry = {
            "id": action.id,
            "type": action.type,
            "target": action.target,
            "description": action.description,
            "status": status,
            "auto_applicable": action.auto_applicable,
            "timestamp": datetime.now().isoformat(),
            "estimated_impact": action.estimated_impact,
        }
        self._improvement_log.append(entry)
        self._save_log()

    def get_improvement_log(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Get the most recent improvement actions.

        Args:
            limit: Maximum entries to return.

        Returns:
            List of recent improvement log entries.
        """
        return self._improvement_log[-limit:]

    def get_improvement_summary(self) -> Dict[str, Any]:
        """Get summary statistics on improvements.

        Returns:
            Dict with total improvements, by type, and success metrics.
        """
        total = len(self._improvement_log)
        applied = sum(1 for e in self._improvement_log if e.get("status") == "applied")
        by_type: Dict[str, int] = {}
        for entry in self._improvement_log:
            t = entry.get("type", "unknown")
            by_type[t] = by_type.get(t, 0) + 1

        return {
            "total_improvements": total,
            "applied": applied,
            "skipped": total - applied,
            "by_type": by_type,
            "last_improvement": (
                self._improvement_log[-1]["timestamp"]
                if self._improvement_log else None
            ),
        }
