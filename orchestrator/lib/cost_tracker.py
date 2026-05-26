"""Cost tracking library with dual-provider support.

Monitors and enforces per-agent and per-session cost limits across
Anthropic (Claude) and DeepSeek (Reasonix) providers.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional


# Model pricing per 1K tokens (input, output)
MODEL_PRICING = {
    "claude-haiku-3-5": (0.0008, 0.004),
    "claude-sonnet-4-6": (0.003, 0.015),
    "claude-opus-4-6": (0.015, 0.075),
    "deepseek-v4-flash": (0.00014, 0.00028),          # $0.14/M input, $0.28/M output
    "deepseek-v4-flash-cached": (0.0000028, 0.00028),  # $0.0028/M cached input
}

# Cost multiplier: Claude Sonnet is ~20x more expensive than DeepSeek Flash
DEEPSEEK_COST_RATIO = 20.0


@dataclass
class CostEntry:
    agent: str
    task_id: str
    tokens: int
    cost: float
    provider: str = "anthropic"  # "anthropic" | "deepseek"
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    cache_hit_tokens: int = 0
    cache_miss_tokens: int = 0
    model: Optional[str] = None


class CostTracker:
    """Tracks costs across Anthropic and DeepSeek providers."""

    def __init__(self, cost_limits: Optional[Dict[str, float]] = None,
                 session_budget: float = 25.00):
        self.cost_limits = cost_limits or {}
        self.session_budget = session_budget
        self.entries: List[CostEntry] = []
        self.agent_totals: Dict[str, float] = {}
        self._provider_totals: Dict[str, float] = {"anthropic": 0.0, "deepseek": 0.0}
        self._provider_task_counts: Dict[str, int] = {"anthropic": 0, "deepseek": 0}

    def record(self, agent: str, task_id: str, tokens: int, cost: float,
               provider: str = "anthropic", cache_hit_tokens: int = 0,
               cache_miss_tokens: int = 0, model: Optional[str] = None):
        entry = CostEntry(
            agent=agent, task_id=task_id, tokens=tokens, cost=cost,
            provider=provider, cache_hit_tokens=cache_hit_tokens,
            cache_miss_tokens=cache_miss_tokens, model=model,
        )
        self.entries.append(entry)
        self.agent_totals[agent] = self.agent_totals.get(agent, 0.0) + cost
        self._provider_totals[provider] = self._provider_totals.get(provider, 0.0) + cost
        self._provider_task_counts[provider] = self._provider_task_counts.get(provider, 0) + 1

    def is_over_budget(self, agent: str) -> bool:
        limit = self.cost_limits.get(agent)
        if limit is None:
            return False
        return self.agent_totals.get(agent, 0.0) >= limit

    def is_session_over_budget(self) -> bool:
        return self.total_cost >= self.session_budget

    @property
    def total_cost(self) -> float:
        return sum(e.cost for e in self.entries)

    @property
    def anthropic_cost(self) -> float:
        return self._provider_totals.get("anthropic", 0.0)

    @property
    def deepseek_cost(self) -> float:
        return self._provider_totals.get("deepseek", 0.0)

    def report(self) -> str:
        lines = ["=== Cost Report ==="]
        for agent, total in self.agent_totals.items():
            limit = self.cost_limits.get(agent, float("inf"))
            pct = (total / limit * 100) if limit > 0 else 0
            lines.append(f"  {agent}: ${total:.2f} / ${limit:.2f} ({pct:.0f}%)")
        lines.append(f"  TOTAL: ${self.total_cost:.2f}")
        return "\n".join(lines)

    def get_hybrid_report(self) -> Dict:
        """Generate a cost comparison report with savings projection."""
        total = self.total_cost
        anthropic = self.anthropic_cost
        deepseek = self.deepseek_cost

        # Estimate pure-Claude cost: DeepSeek tasks would have cost ~20x more via Claude
        pure_claude_estimate = anthropic + (deepseek * DEEPSEEK_COST_RATIO)
        savings = pure_claude_estimate - total
        savings_pct = (savings / pure_claude_estimate * 100) if pure_claude_estimate > 0 else 0

        return {
            "total_cost_usd": round(total, 4),
            "anthropic_cost_usd": round(anthropic, 4),
            "deepseek_cost_usd": round(deepseek, 4),
            "pure_claude_projected_usd": round(pure_claude_estimate, 4),
            "savings_usd": round(savings, 4),
            "savings_percent": round(savings_pct, 1),
            "task_distribution": dict(self._provider_task_counts),
            "cache_efficiency": self._calculate_cache_efficiency(),
            "budget_remaining_usd": round(self.session_budget - total, 4),
            "budget_percent_used": round((total / self.session_budget) * 100, 1)
            if self.session_budget > 0 else 100.0,
        }

    def _calculate_cache_efficiency(self) -> Dict:
        deepseek_entries = [e for e in self.entries if e.provider == "deepseek"]
        if not deepseek_entries:
            return {"hit_rate_percent": 0.0, "tokens_saved": 0,
                    "estimated_savings_from_cache_usd": 0.0}

        total_hit = sum(e.cache_hit_tokens for e in deepseek_entries)
        total_miss = sum(e.cache_miss_tokens for e in deepseek_entries)
        total_tokens = total_hit + total_miss

        hit_rate = (total_hit / total_tokens * 100) if total_tokens > 0 else 0.0
        # Cache hits save ~$0.1372 per 1M tokens vs cache misses
        savings_from_cache = total_hit * 0.0001372

        return {
            "hit_rate_percent": round(hit_rate, 1),
            "tokens_saved": total_hit,
            "estimated_savings_from_cache_usd": round(savings_from_cache, 4),
        }
