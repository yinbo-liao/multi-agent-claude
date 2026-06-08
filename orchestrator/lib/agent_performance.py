"""Agent performance tracker for continuous improvement.

Tracks per-agent metrics across sessions, updates agent-performance.json,
and provides comparative analysis and efficiency scoring.

Architecture:
    AgentPerformanceTracker
      ├── load() → current performance data
      ├── record_task(agent, task_id, result) → update metrics
      ├── get_agent_stats(agent_name) → performance summary
      ├── compare_agents() → comparative analysis
      ├── detect_degradation() → agents with declining performance
      └── save() → persist to agent-performance.json

Usage:
    from orchestrator.lib.agent_performance import AgentPerformanceTracker

    tracker = AgentPerformanceTracker()
    tracker.record_task("coder", "TASK-001", {
        "status": "success", "duration_s": 45, "cost_usd": 0.12,
        "gate_results": {"passed": 4, "failed": 0},
    })
    tracker.save()
"""

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class AgentStats:
    """Performance statistics for a single agent."""
    agent_name: str
    model: str = ""
    tasks_completed: int = 0
    tasks_failed: int = 0
    total_cost_usd: float = 0.0
    avg_cost_per_task_usd: float = 0.0
    total_duration_s: float = 0.0
    avg_duration_s: float = 0.0
    gate_pass_rate: float = 100.0
    total_gates_passed: int = 0
    total_gates_failed: int = 0
    common_failures: List[str] = field(default_factory=list)
    hybrid: bool = False  # Whether agent uses hybrid routing


class AgentPerformanceTracker:
    """Tracks and analyzes per-agent performance across sessions.

    Reads/writes agent-performance.json and provides:
    - Per-agent statistics (tasks, cost, duration, gate pass rate)
    - Comparative analysis across agents
    - Degradation detection
    - Efficiency scoring (tasks per dollar)
    """

    def __init__(self, memory_dir: Optional[str] = None):
        """Initialize the tracker.

        Args:
            memory_dir: Path to memory directory.
        """
        self.memory_dir = Path(memory_dir) if memory_dir else Path(".claude/memory")
        self.perf_file = self.memory_dir / "agent-performance.json"
        self._data: Dict[str, Any] = {}
        self._loaded = False

    @property
    def data(self) -> Dict[str, Any]:
        """Return loaded performance data."""
        if not self._loaded:
            self.load()
        return self._data

    def load(self) -> Dict[str, Any]:
        """Load agent performance data from JSON.

        Returns:
            Parsed performance data dict.
        """
        if not self.perf_file.exists():
            self._data = {"agents": {}, "last_updated": ""}
            self._loaded = True
            return self._data

        try:
            with open(self.perf_file, "r", encoding="utf-8") as f:
                self._data = json.load(f)
        except (json.JSONDecodeError, OSError):
            self._data = {"agents": {}, "last_updated": ""}

        self._data.setdefault("agents", {})
        self._loaded = True
        return self._data

    def save(self) -> None:
        """Persist performance data to JSON file.

        Merges with existing file data to preserve pre-configured
        agent entries that haven't been tracked yet.
        """
        self._data["last_updated"] = datetime.now().isoformat()
        self.memory_dir.mkdir(parents=True, exist_ok=True)

        # Merge with existing file data to preserve pre-configured agents
        merged = {}
        if self.perf_file.exists():
            try:
                with open(self.perf_file, "r", encoding="utf-8") as f:
                    existing = json.load(f)
                # Start with existing agents, then overlay tracked data
                merged["agents"] = existing.get("agents", {})
                merged["agents"].update(self._data.get("agents", {}))
                merged["last_updated"] = self._data["last_updated"]
                # Preserve other metadata fields
                for key in ("description", "version"):
                    if key in existing:
                        merged[key] = existing[key]
            except (json.JSONDecodeError, OSError):
                merged = dict(self._data)
        else:
            merged = dict(self._data)

        try:
            with open(self.perf_file, "w", encoding="utf-8") as f:
                json.dump(merged, f, indent=2)
        except OSError:
            pass

    # ---- Recording ----

    def record_task(
        self,
        agent_name: str,
        task_id: str,
        result: Dict[str, Any],
    ) -> None:
        """Record a completed task for an agent.

        Args:
            agent_name: Agent that executed the task.
            task_id: Unique task identifier.
            result: Dict with status, duration_s, cost_usd, gate_results.
        """
        self.data  # Ensure loaded

        agents = self._data.setdefault("agents", {})
        if agent_name not in agents:
            agents[agent_name] = self._new_agent_record(agent_name)

        agent = agents[agent_name]
        status = result.get("status", "unknown")

        if status == "success":
            agent["tasks_completed"] = agent.get("tasks_completed", 0) + 1
        else:
            agent["tasks_failed"] = agent.get("tasks_failed", 0) + 1

        # Cost tracking
        cost = result.get("cost_usd", result.get("cost", 0.0))
        agent["total_cost_usd"] = agent.get("total_cost_usd", 0.0) + cost

        # Duration tracking
        duration = result.get("duration_s", result.get("elapsed", 0.0))
        agent["total_duration_s"] = agent.get("total_duration_s", 0.0) + duration

        # Gate results
        gate_results = result.get("gate_results", {})
        passed = gate_results.get("passed", 0) if isinstance(gate_results, dict) else 0
        failed = gate_results.get("failed", 0) if isinstance(gate_results, dict) else 0
        agent["total_gates_passed"] = agent.get("total_gates_passed", 0) + passed
        agent["total_gates_failed"] = agent.get("total_gates_failed", 0) + failed

        # Recalculate averages
        total_tasks = max(agent["tasks_completed"], 1)
        agent["avg_cost_per_task_usd"] = round(agent["total_cost_usd"] / total_tasks, 4)
        agent["avg_duration_s"] = round(agent["total_duration_s"] / total_tasks, 1)

        total_gates = agent["total_gates_passed"] + agent["total_gates_failed"]
        if total_gates > 0:
            agent["gate_pass_rate"] = round(
                (agent["total_gates_passed"] / total_gates) * 100, 1
            )

        # Track failures
        if status != "success" and result.get("error"):
            agent.setdefault("common_failures", [])
            err = str(result["error"])[:80]
            if err not in agent["common_failures"]:
                agent["common_failures"].append(err)
                if len(agent["common_failures"]) > 10:
                    agent["common_failures"] = agent["common_failures"][-10:]

    # ---- Analysis ----

    def get_agent_stats(self, agent_name: str) -> Optional[AgentStats]:
        """Get statistics for a specific agent.

        Args:
            agent_name: Name of the agent.

        Returns:
            AgentStats or None if agent not found.
        """
        agents = self.data.get("agents", {})
        agent_data = agents.get(agent_name)
        if not agent_data:
            return None

        return AgentStats(
            agent_name=agent_name,
            model=agent_data.get("model", ""),
            tasks_completed=agent_data.get("tasks_completed", 0),
            tasks_failed=agent_data.get("tasks_failed", 0),
            total_cost_usd=agent_data.get("total_cost_usd", 0.0),
            avg_cost_per_task_usd=agent_data.get("avg_cost_per_task_usd", 0.0),
            total_duration_s=agent_data.get("total_duration_s", 0.0),
            avg_duration_s=agent_data.get("avg_duration_s", 0.0),
            gate_pass_rate=agent_data.get("gate_pass_rate", 100.0),
            total_gates_passed=agent_data.get("total_gates_passed", 0),
            total_gates_failed=agent_data.get("total_gates_failed", 0),
            common_failures=agent_data.get("common_failures", []),
            hybrid=agent_data.get("hybrid", False),
        )

    def compare_agents(self) -> List[Dict[str, Any]]:
        """Compare all agents by efficiency (tasks per dollar).

        Returns:
            List of agent comparison dicts sorted by efficiency.
        """
        agents = self.data.get("agents", {})
        rankings = []

        for name, data in agents.items():
            tasks = max(data.get("tasks_completed", 0), 1)
            cost = max(data.get("total_cost_usd", 0), 0.01)
            rankings.append({
                "agent": name,
                "model": data.get("model", "unknown"),
                "tasks_completed": tasks,
                "cost_usd": round(cost, 4),
                "efficiency": round(tasks / cost, 2),  # tasks per dollar
                "gate_pass_rate": data.get("gate_pass_rate", 100.0),
                "avg_duration_s": data.get("avg_duration_s", 0.0),
                "hybrid": data.get("hybrid", False),
            })

        return sorted(rankings, key=lambda r: -r["efficiency"])

    def detect_degradation(self, threshold: float = 10.0) -> List[Dict[str, Any]]:
        """Detect agents whose gate pass rate has degraded significantly.

        Args:
            threshold: Percentage point drop to flag as degradation.

        Returns:
            List of degrading agent reports.
        """
        agents = self.data.get("agents", {})
        degrading = []

        for name, data in agents.items():
            current_rate = data.get("gate_pass_rate", 100.0)
            # Compare with historical baseline if available
            historical = data.get("historical_baseline", current_rate)
            drop = historical - current_rate

            if drop >= threshold:
                degrading.append({
                    "agent": name,
                    "current_pass_rate": current_rate,
                    "historical_baseline": historical,
                    "drop_pct": round(drop, 1),
                    "common_failures": data.get("common_failures", []),
                })

        return sorted(degrading, key=lambda d: -d["drop_pct"])

    def get_efficiency_report(self) -> Dict[str, Any]:
        """Generate an efficiency report across all agents.

        Returns:
            Dict with rankings, cost breakdown, and recommendations.
        """
        rankings = self.compare_agents()
        degrading = self.detect_degradation()

        total_cost = sum(r["cost_usd"] for r in rankings)
        total_tasks = sum(r["tasks_completed"] for r in rankings)

        # Find most and least efficient
        most_efficient = rankings[0] if rankings else None
        hybrid_agents = [r for r in rankings if r.get("hybrid")]
        non_hybrid = [r for r in rankings if not r.get("hybrid")]

        hybrid_cost = sum(r["cost_usd"] for r in hybrid_agents)
        non_hybrid_cost = sum(r["cost_usd"] for r in non_hybrid)

        return {
            "timestamp": datetime.now().isoformat(),
            "overview": {
                "total_agents": len(rankings),
                "total_tasks_completed": total_tasks,
                "total_cost_usd": round(total_cost, 4),
                "avg_efficiency": round(total_tasks / max(total_cost, 0.01), 2),
            },
            "rankings": rankings,
            "hybrid_savings": {
                "hybrid_agent_count": len(hybrid_agents),
                "hybrid_cost_usd": round(hybrid_cost, 4),
                "non_hybrid_cost_usd": round(non_hybrid_cost, 4),
                "estimated_savings_pct": round(
                    ((non_hybrid_cost * 20) - hybrid_cost) / max(non_hybrid_cost * 20, 0.01) * 100, 1
                ) if hybrid_agents else 0.0,
            },
            "degrading_agents": degrading,
            "most_efficient": most_efficient,
        }

    # ---- Helpers ----

    @staticmethod
    def _new_agent_record(name: str) -> Dict[str, Any]:
        """Create a new agent performance record."""
        return {
            "tasks_completed": 0,
            "tasks_failed": 0,
            "total_cost_usd": 0.0,
            "avg_cost_per_task_usd": 0.0,
            "total_duration_s": 0.0,
            "avg_duration_s": 0.0,
            "gate_pass_rate": 100.0,
            "total_gates_passed": 0,
            "total_gates_failed": 0,
            "common_failures": [],
            "historical_baseline": 100.0,
            "model": "",
            "hybrid": False,
        }
