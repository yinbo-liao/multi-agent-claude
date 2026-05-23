# Cost tracking library
# Monitors and enforces per-agent and per-session cost limits

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List


@dataclass
class CostEntry:
    agent: str
    task_id: str
    tokens: int
    cost: float
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


class CostTracker:
    def __init__(self, cost_limits: Dict[str, float] = None):
        self.cost_limits = cost_limits or {}
        self.entries: List[CostEntry] = []
        self.agent_totals: Dict[str, float] = {}

    def record(self, agent: str, task_id: str, tokens: int, cost: float):
        entry = CostEntry(agent=agent, task_id=task_id, tokens=tokens, cost=cost)
        self.entries.append(entry)
        self.agent_totals[agent] = self.agent_totals.get(agent, 0.0) + cost

    def is_over_budget(self, agent: str) -> bool:
        limit = self.cost_limits.get(agent)
        if limit is None:
            return False
        return self.agent_totals.get(agent, 0.0) >= limit

    @property
    def total_cost(self) -> float:
        return sum(e.cost for e in self.entries)

    def report(self) -> str:
        lines = ["=== Cost Report ==="]
        for agent, total in self.agent_totals.items():
            limit = self.cost_limits.get(agent, float("inf"))
            pct = (total / limit * 100) if limit > 0 else 0
            lines.append(f"  {agent}: ${total:.2f} / ${limit:.2f} ({pct:.0f}%)")
        lines.append(f"  TOTAL: ${self.total_cost:.2f}")
        return "\n".join(lines)
