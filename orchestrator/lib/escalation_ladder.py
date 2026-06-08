"""Escalation ladder for cost-aware quality-preserving task execution.

Implements a Flash → Pro → Claude escalation chain:
- Flash: DeepSeek V4 Flash — cheapest, fastest, default for TACTICAL
- Pro: DeepSeek V4 Pro — higher quality, still cost-effective
- Claude: Anthropic Claude — maximum quality, fallback of last resort

Ladder rules:
1. Start at the preset dictated by complexity score
2. If the response fails quality gate, escalate to next tier
3. If the response passes but with low confidence, re-evaluate
4. Cost ceiling enforced at each tier
5. After max_escalations, accept best result or fail

Architecture:
    EscalationLadder
      ├── execute(task) → EscalationResult
      ├── _try_preset(preset) → ProviderResponse
      ├── _evaluate_quality(response) → QualityVerdict
      └── _escalate(current_preset) → next preset
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

from orchestrator.lib.provider_adapters import (
    ProviderAdapter, ProviderResponse, ProviderFactory,
)


class LadderPreset(Enum):
    """Escalation presets in order of cost/quality."""
    FLASH = "flash"      # DeepSeek V4 Flash — ~$0.14/M, fast, 78% cache hit
    PRO = "pro"          # DeepSeek V4 Pro — ~$0.42/M, better quality
    CLAUDE = "claude"    # Anthropic Claude — $3-15/M, maximum quality
    REASONING = "reasoning"  # Resonix — $15-60/M, reasoning-specific

    @property
    def tier(self) -> int:
        """Numeric tier (0 = cheapest, 3 = most expensive)."""
        return {"flash": 0, "pro": 1, "claude": 2, "reasoning": 3}[self.value]

    @property
    def provider_name(self) -> str:
        """Map preset to provider adapter name."""
        return {
            "flash": "deepseek",
            "pro": "deepseek",
            "claude": "anthropic",
            "reasoning": "resonix",
        }[self.value]

    @property
    def model_name(self) -> str:
        """Map preset to specific model name."""
        return {
            "flash": "deepseek-chat",
            "pro": "deepseek-reasoner",
            "claude": "claude-sonnet-4-6",
            "reasoning": "resonix-reasoner-v2",
        }[self.value]

    @property
    def cost_per_1k_output(self) -> float:
        """Output cost per 1K tokens."""
        return {
            "flash": 0.0028,
            "pro": 0.008,
            "claude": 0.015,
            "reasoning": 0.060,
        }[self.value]

    @property
    def budget_cap(self) -> float:
        """Maximum budget for this preset per task."""
        return {
            "flash": 1.00,
            "pro": 3.00,
            "claude": 5.00,
            "reasoning": 8.00,
        }[self.value]

    def next(self) -> Optional["LadderPreset"]:
        """Get the next escalation tier, or None if at top."""
        order = [LadderPreset.FLASH, LadderPreset.PRO,
                 LadderPreset.CLAUDE, LadderPreset.REASONING]
        try:
            idx = order.index(self)
            return order[idx + 1] if idx + 1 < len(order) else None
        except (ValueError, IndexError):
            return None


@dataclass
class QualityVerdict:
    """Quality evaluation of a provider response."""
    score: float  # 0.0 – 10.0
    passed: bool  # score >= threshold
    issues: List[str] = field(default_factory=list)
    threshold: float = 9.0


@dataclass
class EscalationResult:
    """Result of an escalation ladder execution."""
    task_id: str
    success: bool
    final_preset: str
    response: Optional[ProviderResponse] = None
    total_cost_usd: float = 0.0
    total_latency_ms: float = 0.0
    escalations: int = 0
    escalation_path: List[str] = field(default_factory=list)
    verdict: Optional[QualityVerdict] = None
    error: Optional[str] = None


class EscalationLadder:
    """Flash → Pro → Claude escalation with quality gates.

    Attempts execution at the lowest appropriate tier and escalates
    if quality thresholds aren't met. Tracks full path for cost
    optimization analysis.
    """

    def __init__(
        self,
        adapters: Optional[Dict[str, ProviderAdapter]] = None,
        quality_threshold: float = 9.0,
        max_escalations: int = 3,
        session_budget: float = 25.00,
    ):
        """Initialize the escalation ladder.

        Args:
            adapters: Dict of provider_name → ProviderAdapter.
            quality_threshold: Minimum score to accept (0-10).
            max_escalations: Maximum number of tier escalations.
            session_budget: Hard session cost ceiling.
        """
        self.adapters = adapters or {}
        self.quality_threshold = quality_threshold
        self.max_escalations = max_escalations
        self.session_budget = session_budget
        self._total_session_cost = 0.0

    def execute(
        self,
        task_id: str,
        messages: List[Dict[str, str]],
        start_preset: LadderPreset = LadderPreset.FLASH,
        complexity: float = 0.0,
        quality_evaluator: Optional[Callable[[str], QualityVerdict]] = None,
    ) -> EscalationResult:
        """Execute a task through the escalation ladder.

        Args:
            task_id: Unique task identifier.
            messages: Chat messages for the provider.
            start_preset: Initial preset to try.
            complexity: Task complexity score (0-1). Higher = start higher.
            quality_evaluator: Optional callable that scores response content.

        Returns:
            EscalationResult with final outcome and cost details.
        """
        # Adjust start preset based on complexity
        if complexity > 0.6:
            start_preset = LadderPreset.PRO
        elif complexity > 0.8:
            start_preset = LadderPreset.CLAUDE

        current_preset = start_preset
        path: List[str] = []
        best_response: Optional[ProviderResponse] = None
        best_verdict: Optional[QualityVerdict] = None
        total_cost = 0.0
        total_latency = 0.0

        for escalation in range(self.max_escalations + 1):
            if current_preset is None:
                break

            path.append(current_preset.value)

            # Check budget
            if self._total_session_cost + total_cost >= self.session_budget:
                return EscalationResult(
                    task_id=task_id, success=False,
                    final_preset=current_preset.value,
                    total_cost_usd=total_cost,
                    total_latency_ms=total_latency,
                    escalations=escalation,
                    escalation_path=path,
                    error="Session budget exceeded",
                )

            # Get adapter for this preset
            adapter = self._get_adapter(current_preset)
            if adapter is None:
                current_preset = current_preset.next()
                continue

            # Try execution
            response = adapter.chat(messages, model=current_preset.model_name)
            total_cost += response.cost_usd
            total_latency += response.latency_ms

            if response.error:
                # Provider error — escalate immediately
                current_preset = current_preset.next()
                continue

            # Evaluate quality
            verdict = None
            if quality_evaluator:
                verdict = quality_evaluator(response.content)
            else:
                # Default: accept if no error
                verdict = QualityVerdict(score=10.0, passed=True)

            if verdict.passed:
                self._total_session_cost += total_cost
                return EscalationResult(
                    task_id=task_id, success=True,
                    final_preset=current_preset.value,
                    response=response,
                    total_cost_usd=round(total_cost, 6),
                    total_latency_ms=round(total_latency, 1),
                    escalations=escalation,
                    escalation_path=path,
                    verdict=verdict,
                )

            # Track best so far
            if best_verdict is None or verdict.score > best_verdict.score:
                best_response = response
                best_verdict = verdict

            # Escalate
            current_preset = current_preset.next()

        # Exhausted all tiers — return best attempt
        self._total_session_cost += total_cost
        return EscalationResult(
            task_id=task_id,
            success=best_verdict is not None and best_verdict.passed,
            final_preset=path[-1] if path else start_preset.value,
            response=best_response,
            total_cost_usd=round(total_cost, 6),
            total_latency_ms=round(total_latency, 1),
            escalations=len(path) - 1,
            escalation_path=path,
            verdict=best_verdict,
            error="All tiers exhausted" if not best_verdict or not best_verdict.passed else None,
        )

    def _get_adapter(self, preset: LadderPreset) -> Optional[ProviderAdapter]:
        """Get the adapter for a preset tier.

        Returns None if the adapter is not configured or unhealthy.
        """
        provider_name = preset.provider_name
        adapter = self.adapters.get(provider_name)
        if adapter is None:
            try:
                adapter = ProviderFactory.create(provider_name)
            except ValueError:
                return None

        # Skip unhealthy adapters
        if not adapter.is_healthy:
            return None

        return adapter

    def get_cost_summary(self) -> Dict[str, Any]:
        """Get cost summary across all ladder executions.

        Returns:
            Dict with total_cost, preset_breakdown, and budget status.
        """
        return {
            "total_session_cost_usd": round(self._total_session_cost, 4),
            "budget_remaining_usd": round(self.session_budget - self._total_session_cost, 4),
            "budget_percent_used": round(
                (self._total_session_cost / self.session_budget) * 100, 1
            ) if self.session_budget > 0 else 100.0,
            "session_budget_usd": self.session_budget,
        }

    @staticmethod
    def select_start_preset(complexity: float, task_classification: str) -> LadderPreset:
        """Select the optimal starting preset based on task characteristics.

        Args:
            complexity: Task complexity score (0-1).
            task_classification: STRATEGIC, TACTICAL, or REASONING.

        Returns:
            Recommended starting LadderPreset.
        """
        if task_classification == "STRATEGIC":
            return LadderPreset.CLAUDE
        elif task_classification == "REASONING":
            return LadderPreset.REASONING
        elif complexity >= 0.6:
            return LadderPreset.PRO
        else:
            return LadderPreset.FLASH
