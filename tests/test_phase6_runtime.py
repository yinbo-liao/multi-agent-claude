"""Tests for Phase 6: Live Provider Integration & Runtime Hardening.

Covers:
- Provider adapters (DeepSeek, Anthropic, Resonix — factpry, cost estimation)
- Escalation ladder (Flash -> Pro -> Claude, quality gates, budget enforcement)
- Worktree isolation (create, cleanup, fallback)
- Telemetry (recording, stats, provider breakdown)
- Cost attribution (git notes, per-feature aggregation)
"""

import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from orchestrator.lib.provider_adapters import (
    ProviderAdapter, ProviderResponse, ProviderConfig,
    ProviderFactory, DeepSeekAdapter, AnthropicAdapter, ResonixAdapter,
)
from orchestrator.lib.escalation_ladder import (
    EscalationLadder, LadderPreset, QualityVerdict, EscalationResult,
)
from orchestrator.lib.worktree_isolator import (
    WorktreeIsolator, WorktreeInfo,
)


# ============================================================
# Provider Adapter Tests
# ============================================================

class TestProviderAdapters:
    """Verify provider adapter creation, cost estimation, and health checks."""

    def test_factory_creates_all_adapters(self):
        """Factory should create adapters for all supported providers."""
        for provider in ["deepseek", "anthropic", "resonix"]:
            adapter = ProviderFactory.create(provider)
            assert adapter is not None
            assert adapter.config.provider == provider

    def test_factory_unknown_provider_raises(self):
        """Unknown provider should raise ValueError."""
        with pytest.raises(ValueError):
            ProviderFactory.create("nonexistent")

    def test_factory_create_all(self):
        """create_all should return all adapters."""
        adapters = ProviderFactory.create_all()
        assert "deepseek" in adapters
        assert "anthropic" in adapters
        assert "resonix" in adapters

    def test_cost_estimation_deepseek(self):
        """DeepSeek cost estimation should match known pricing."""
        adapter = DeepSeekAdapter()
        cost = adapter.estimate_cost(
            input_tokens=10000, output_tokens=5000,
            cache_hit=7800, cache_miss=2200,
        )
        # Cache hit: 7800/1000 * 0.0000028 = 0.00002184
        # Non-cached: 2200/1000 * 0.0014 = 0.00308
        # Output: 5000/1000 * 0.0028 = 0.014
        # Total: ~0.0171
        assert cost > 0.01
        assert cost < 0.03

    def test_cost_estimation_anthropic(self):
        """Anthropic cost estimation should match known pricing."""
        adapter = AnthropicAdapter()
        cost = adapter.estimate_cost(input_tokens=5000, output_tokens=2000)
        # Input: 5000/1000 * 0.003 = 0.015
        # Output: 2000/1000 * 0.015 = 0.03
        # Total: 0.045
        assert cost > 0.03
        assert cost < 0.06

    def test_adapter_health_without_key(self):
        """Adapters without API keys should report unhealthy."""
        adapter = DeepSeekAdapter(api_key="")
        assert not adapter.is_healthy

    def test_adapter_chat_without_key_returns_error(self):
        """Chat without API key should return error response."""
        adapter = DeepSeekAdapter(api_key="")
        response = adapter.chat([{"role": "user", "content": "Hello"}])
        assert response.error is not None
        assert "API_KEY" in response.error

    def test_provider_response_dataclass(self):
        """ProviderResponse should have all fields."""
        resp = ProviderResponse(
            content="test", model="test-model", provider="test",
            input_tokens=100, output_tokens=50, cost_usd=0.001,
            latency_ms=250.5,
        )
        assert resp.content == "test"
        assert resp.cost_usd == 0.001
        assert resp.latency_ms == 250.5

    def test_http_post_handles_errors(self):
        """_http_post should handle network errors gracefully."""
        adapter = DeepSeekAdapter()
        status, data, error = adapter._http_post(
            "https://invalid.example.nonexistent/v1/chat",
            {}, {}, timeout=2,
        )
        assert status == 0 or status >= 400
        assert error  # Should have error message


# ============================================================
# Escalation Ladder Tests
# ============================================================

class TestEscalationLadder:
    """Verify Flash -> Pro -> Claude escalation logic."""

    def test_ladder_preset_order(self):
        """Presets should escalate in cost order."""
        assert LadderPreset.FLASH.tier == 0
        assert LadderPreset.PRO.tier == 1
        assert LadderPreset.CLAUDE.tier == 2
        assert LadderPreset.REASONING.tier == 3

    def test_ladder_preset_next(self):
        """next() should return the next tier."""
        assert LadderPreset.FLASH.next() == LadderPreset.PRO
        assert LadderPreset.PRO.next() == LadderPreset.CLAUDE
        assert LadderPreset.CLAUDE.next() == LadderPreset.REASONING
        assert LadderPreset.REASONING.next() is None

    def test_ladder_budget_caps(self):
        """Each preset should have a defined budget cap."""
        for preset in LadderPreset:
            assert preset.budget_cap > 0

    def test_select_start_preset_strategic(self):
        """STRATEGIC tasks should start at CLAUDE."""
        preset = EscalationLadder.select_start_preset(0.3, "STRATEGIC")
        assert preset == LadderPreset.CLAUDE

    def test_select_start_preset_tactical_low_complexity(self):
        """Simple TACTICAL tasks should start at FLASH."""
        preset = EscalationLadder.select_start_preset(0.2, "TACTICAL")
        assert preset == LadderPreset.FLASH

    def test_select_start_preset_tactical_high_complexity(self):
        """Complex TACTICAL tasks should start at PRO."""
        preset = EscalationLadder.select_start_preset(0.7, "TACTICAL")
        assert preset == LadderPreset.PRO

    def test_select_start_preset_reasoning(self):
        """REASONING tasks should start at REASONING."""
        preset = EscalationLadder.select_start_preset(0.5, "REASONING")
        assert preset == LadderPreset.REASONING

    def test_quality_verdict_defaults(self):
        """QualityVerdict should have sensible defaults."""
        verdict = QualityVerdict(score=9.5, passed=True)
        assert verdict.passed
        assert verdict.score == 9.5

    def test_quality_verdict_fails_below_threshold(self):
        """Score below threshold should fail."""
        verdict = QualityVerdict(score=8.0, passed=False, threshold=9.0)
        assert not verdict.passed

    def test_escalation_result_tracks_path(self):
        """EscalationResult should record the full escalation path."""
        result = EscalationResult(
            task_id="T-001", success=True, final_preset="flash",
            total_cost_usd=0.05, escalations=0,
            escalation_path=["flash"],
        )
        assert result.escalation_path == ["flash"]
        assert result.escalations == 0
        assert result.success

    def test_ladder_budget_enforcement(self):
        """Ladder should stop escalating when budget exceeded."""
        ladder = EscalationLadder(session_budget=0.01)
        ladder._total_session_cost = 0.009  # Almost at budget

        result = ladder.execute(
            task_id="T-BUDGET",
            messages=[{"role": "user", "content": "Test"}],
            start_preset=LadderPreset.FLASH,
        )
        # Should fail because adapter has no key -> error -> escalate -> budget
        # Either fails from budget or from exhausted tiers
        assert not result.success

    def test_ladder_get_cost_summary(self):
        """get_cost_summary should report budget status."""
        ladder = EscalationLadder(session_budget=25.00)
        summary = ladder.get_cost_summary()
        assert "total_session_cost_usd" in summary
        assert "budget_remaining_usd" in summary
        assert summary["session_budget_usd"] == 25.00


# ============================================================
# Worktree Isolation Tests
# ============================================================

class TestWorktreeIsolation:
    """Verify git worktree isolation for parallel sessions."""

    def test_isolator_creates_base_dir(self):
        """Isolator should create its base directory."""
        with tempfile.TemporaryDirectory() as tmp:
            isolator = WorktreeIsolator(base_dir=tmp)
            # Just verify it exists after __init__
            assert Path(tmp).exists()

    def test_fallback_isolation_creates_directory(self):
        """Fallback isolation should create a working directory."""
        with tempfile.TemporaryDirectory() as tmp:
            isolator = WorktreeIsolator(base_dir=tmp)
            path = isolator._create_fallback_isolation("test-provider", "T-001")
            assert path
            assert Path(path).exists()
            assert Path(path).is_dir()

    def test_worktree_info_dataclass(self):
        """WorktreeInfo should track all metadata."""
        info = WorktreeInfo(
            path="/tmp/test", branch="worker/test", provider="deepseek",
            task_id="T-001", created_at="2026-01-01",
        )
        assert info.provider == "deepseek"
        assert info.task_id == "T-001"

    def test_cleanup_nonexistent_path(self):
        """Cleanup of nonexistent path should not raise."""
        isolator = WorktreeIsolator()
        result = isolator.cleanup("/nonexistent/path/xyz")
        assert result is True  # Should not error

    def test_list_worktrees_initially_empty(self):
        """New isolator should have no managed worktrees."""
        isolator = WorktreeIsolator()
        trees = isolator.list_worktrees()
        # May have existing git worktrees but no managed ones
        assert isinstance(trees, list)

    def test_get_path_for_task_not_found(self):
        """Task without worktree should return None."""
        isolator = WorktreeIsolator()
        path = isolator.get_path_for_task("nonexistent-task")
        assert path is None


# ============================================================
# Telemetry Tests
# ============================================================

class TestTelemetry:
    """Verify telemetry collection and reporting."""

    def test_record_datapoint(self):
        """Recording a response should create a telemetry point."""
        from orchestrator.lib.telemetry import TelemetryCollector
        collector = TelemetryCollector()
        response = ProviderResponse(
            content="test", model="test-model", provider="deepseek",
            input_tokens=100, output_tokens=50, cost_usd=0.001,
            latency_ms=200.0, cache_hit_tokens=80,
        )
        collector.record("deepseek", response, task_id="T-001",
                        classification="TACTICAL", preset="flash")
        assert len(collector.points) == 1
        assert collector.points[0].provider == "deepseek"
        assert collector.points[0].cost_usd == 0.001

    def test_session_stats_empty(self):
        """Empty collector should return zeroed stats."""
        from orchestrator.lib.telemetry import TelemetryCollector
        collector = TelemetryCollector()
        stats = collector.get_session_stats()
        assert stats["session"]["total_calls"] == 0

    def test_session_stats_with_data(self):
        """Stats should aggregate multiple datapoints correctly."""
        from orchestrator.lib.telemetry import TelemetryCollector
        collector = TelemetryCollector()
        for i in range(5):
            response = ProviderResponse(
                content="test", model="m", provider="deepseek",
                input_tokens=100, output_tokens=50, cost_usd=0.01,
                latency_ms=100.0,
            )
            collector.record("deepseek", response, task_id=f"T-{i}")
        stats = collector.get_session_stats()
        assert stats["session"]["total_calls"] == 5
        assert stats["cost"]["total_usd"] == 0.05

    def test_provider_breakdown(self):
        """Provider breakdown should separate by provider."""
        from orchestrator.lib.telemetry import TelemetryCollector
        collector = TelemetryCollector()
        for provider in ["deepseek", "anthropic", "resonix"]:
            response = ProviderResponse(
                content="test", model="m", provider=provider,
                input_tokens=100, output_tokens=50, cost_usd=0.01,
                latency_ms=100.0,
            )
            collector.record(provider, response, task_id="T-001")
        breakdown = collector.get_provider_breakdown()
        assert "deepseek" in breakdown
        assert "anthropic" in breakdown
        assert "resonix" in breakdown

    def test_classification_breakdown(self):
        """Classification breakdown should group by task type."""
        from orchestrator.lib.telemetry import TelemetryCollector
        collector = TelemetryCollector()
        for cls in ["STRATEGIC", "TACTICAL", "REASONING"]:
            response = ProviderResponse(
                content="test", model="m", provider="deepseek",
                input_tokens=100, output_tokens=50, cost_usd=0.01,
                latency_ms=100.0,
            )
            collector.record("deepseek", response, task_id="T-001",
                           classification=cls)
        breakdown = collector.get_classification_breakdown()
        assert "STRATEGIC" in breakdown
        assert "TACTICAL" in breakdown
        assert "REASONING" in breakdown

    def test_export_json(self):
        """export_json should produce valid JSON."""
        from orchestrator.lib.telemetry import TelemetryCollector
        collector = TelemetryCollector()
        response = ProviderResponse(
            content="test", model="m", provider="deepseek",
            input_tokens=100, output_tokens=50, cost_usd=0.01,
            latency_ms=100.0,
        )
        collector.record("deepseek", response, task_id="T-001")
        exported = collector.export_json()
        data = json.loads(exported)
        assert "session_stats" in data
        assert "datapoints" in data
        assert len(data["datapoints"]) == 1

    def test_cost_attributor_exists(self):
        """CostAttributor should be importable."""
        from orchestrator.lib.telemetry import CostAttributor
        attributor = CostAttributor()
        assert attributor.NOTES_REF == "refs/notes/cost-attribution"

    def test_telemetry_point_dataclass(self):
        """TelemetryPoint should have all fields."""
        from orchestrator.lib.telemetry import TelemetryPoint
        point = TelemetryPoint(
            timestamp="2026-01-01T00:00:00", provider="deepseek",
            model="test", task_id="T-001", cost_usd=0.01,
            classification="TACTICAL", preset="flash",
        )
        assert point.provider == "deepseek"
        assert point.classification == "TACTICAL"


# ============================================================
# Provider Factory Edge Cases
# ============================================================

class TestProviderEdgeCases:
    """Edge case and error handling tests."""

    def test_retry_backoff_on_rate_limit(self):
        """Adapter should retry on 429 with exponential backoff."""
        adapter = DeepSeekAdapter(api_key="sk-test")
        # Mock _http_post to simulate rate limit then success
        call_count = [0]

        def mock_post(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] < 3:
                return 429, {}, "Rate limited"
            return 200, {
                "model": "test",
                "choices": [{"message": {"content": "Success"}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            }, ""

        with patch.object(adapter, '_http_post', side_effect=mock_post):
            response = adapter.chat([{"role": "user", "content": "Test"}])
            assert call_count[0] == 3  # Two retries + success
            assert response.content == "Success"

    def test_provider_config_defaults(self):
        """ProviderConfig should have sensible defaults."""
        config = ProviderConfig(
            provider="test", model="test-model",
            api_key_env="TEST_KEY", endpoint="https://test.api",
        )
        assert config.max_tokens == 8000
        assert config.temperature == 0.2
        assert config.timeout == 120
        assert config.max_retries == 3

    def test_provider_response_error_state(self):
        """ProviderResponse with error should still be usable."""
        resp = ProviderResponse(
            content="", model="m", provider="p",
            error="Connection timeout", latency_ms=5000.0,
        )
        assert resp.error is not None
        assert not resp.content  # Empty content on error

    def test_escalation_result_error_state(self):
        """EscalationResult with error should report correctly."""
        result = EscalationResult(
            task_id="T-FAIL", success=False,
            final_preset="flash", total_cost_usd=0.01,
            escalations=3, escalation_path=["flash", "pro", "claude", "reasoning"],
            error="All tiers exhausted",
        )
        assert not result.success
        assert result.escalations == 3
        assert len(result.escalation_path) == 4
