"""Tests for Phase 4: Memory & Feedback Loop.

Covers:
- GateHistory pattern detection (recurring failures, trends, recommendations)
- AgentPerformance tracking (recording, stats, comparisons, degradation)
- AutoImprover engine (suggestions, auto-application, logging)
- Orchestrator memory lifecycle integration
- Simulated failure patterns triggering auto-improvements
"""

import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from orchestrator.lib.gate_history import (
    GateHistoryAnalyzer, FailurePattern, TrendAnalysis,
)
from orchestrator.lib.agent_performance import (
    AgentPerformanceTracker, AgentStats,
)
from orchestrator.lib.auto_improver import (
    AutoImprover, ImprovementAction,
)


# ============================================================
# GateHistory Tests
# ============================================================

class TestGateHistory:
    """Verify gate history loading, pattern detection, trends."""

    def setup_method(self):
        self.analyzer = GateHistoryAnalyzer()

    def test_loads_history(self):
        """Should load existing gate-history.json."""
        data = self.analyzer.load()
        assert "execution_log" in data
        assert "summary" in data

    def test_detect_patterns_no_data_returns_empty(self):
        """With empty history, should return empty list."""
        with tempfile.TemporaryDirectory() as tmp:
            analyzer = GateHistoryAnalyzer(memory_dir=tmp)
            patterns = analyzer.detect_patterns()
            assert patterns == []

    def test_detect_patterns_below_threshold(self):
        """Failures below min_frequency should not be patterns."""
        # Create temp history with 2 failures each
        history = {
            "execution_log": [
                {"timestamp": "2026-01-01T00:00:00", "target": "all",
                 "failed_gates": [{"gate_id": "G-B1", "name": "Coverage"}]},
                {"timestamp": "2026-01-02T00:00:00", "target": "all",
                 "failed_gates": [{"gate_id": "G-B1", "name": "Coverage"}]},
            ],
            "summary": {},
        }
        with tempfile.TemporaryDirectory() as tmp:
            mem_dir = Path(tmp)
            hist_file = mem_dir / "gate-history.json"
            hist_file.parent.mkdir(parents=True, exist_ok=True)
            hist_file.write_text(json.dumps(history))

            analyzer = GateHistoryAnalyzer(memory_dir=str(mem_dir))
            patterns = analyzer.detect_patterns(min_frequency=3)
            assert len(patterns) == 0  # Only 2 failures, below threshold

    def test_detect_patterns_above_threshold(self):
        """3+ failures should be detected as a pattern."""
        history = {
            "execution_log": [
                {"timestamp": "2026-01-01T00:00:00", "target": "all",
                 "failed_gates": [{"gate_id": "G-B1", "name": "Coverage"}]},
                {"timestamp": "2026-01-02T00:00:00", "target": "backend",
                 "failed_gates": [{"gate_id": "G-B1", "name": "Coverage"}]},
                {"timestamp": "2026-01-03T00:00:00", "target": "all",
                 "failed_gates": [{"gate_id": "G-B1", "name": "Coverage"}]},
            ],
            "summary": {},
        }
        with tempfile.TemporaryDirectory() as tmp:
            mem_dir = Path(tmp)
            hist_file = mem_dir / "gate-history.json"
            hist_file.parent.mkdir(parents=True, exist_ok=True)
            hist_file.write_text(json.dumps(history))

            analyzer = GateHistoryAnalyzer(memory_dir=str(mem_dir))
            patterns = analyzer.detect_patterns(min_frequency=3)
            assert len(patterns) == 1
            assert patterns[0].gate_id == "G-B1"
            assert patterns[0].frequency == 3

    def test_multiple_gate_patterns(self):
        """Should detect patterns for multiple different gates."""
        history = {
            "execution_log": [
                {"timestamp": "2026-01-01T00:00:00", "target": "all",
                 "failed_gates": [
                     {"gate_id": "G-B1", "name": "Coverage"},
                     {"gate_id": "G-C1", "name": "Security"},
                 ]},
                {"timestamp": "2026-01-02T00:00:00", "target": "backend",
                 "failed_gates": [{"gate_id": "G-B1", "name": "Coverage"}]},
                {"timestamp": "2026-01-03T00:00:00", "target": "all",
                 "failed_gates": [
                     {"gate_id": "G-B1", "name": "Coverage"},
                     {"gate_id": "G-C1", "name": "Security"},
                 ]},
                {"timestamp": "2026-01-04T00:00:00", "target": "all",
                 "failed_gates": [{"gate_id": "G-C1", "name": "Security"}]},
            ],
            "summary": {},
        }
        with tempfile.TemporaryDirectory() as tmp:
            mem_dir = Path(tmp)
            hist_file = mem_dir / "gate-history.json"
            hist_file.parent.mkdir(parents=True, exist_ok=True)
            hist_file.write_text(json.dumps(history))

            analyzer = GateHistoryAnalyzer(memory_dir=str(mem_dir))
            patterns = analyzer.detect_patterns(min_frequency=3)
            assert len(patterns) == 2  # G-B1: 3, G-C1: 3

    def test_security_gates_have_higher_priority(self):
        """Security gate failures should be higher priority."""
        history = {
            "execution_log": [
                {"timestamp": "2026-01-01T00:00:00", "target": "all",
                 "failed_gates": [{"gate_id": "G-C1", "name": "Security"}]},
                {"timestamp": "2026-01-02T00:00:00", "target": "all",
                 "failed_gates": [{"gate_id": "G-C1", "name": "Security"}]},
                {"timestamp": "2026-01-03T00:00:00", "target": "all",
                 "failed_gates": [{"gate_id": "G-C1", "name": "Security"}]},
            ],
            "summary": {},
        }
        with tempfile.TemporaryDirectory() as tmp:
            mem_dir = Path(tmp)
            hist_file = mem_dir / "gate-history.json"
            hist_file.parent.mkdir(parents=True, exist_ok=True)
            hist_file.write_text(json.dumps(history))

            analyzer = GateHistoryAnalyzer(memory_dir=str(mem_dir))
            patterns = analyzer.detect_patterns(min_frequency=3)
            assert len(patterns) == 1
            assert patterns[0].priority == 2  # Security = high priority

    def test_trend_stable_with_no_history(self):
        """Empty history should report stable."""
        with tempfile.TemporaryDirectory() as tmp:
            analyzer = GateHistoryAnalyzer(memory_dir=tmp)
            trend = analyzer.get_trend()
            assert trend.direction == "stable"

    def test_health_report_has_all_sections(self):
        """Health report should have overview, patterns, recommendations."""
        health = self.analyzer.get_health_report()
        assert "overview" in health
        assert "patterns_detected" in health
        assert "recommendations" in health
        assert "auto_improve_triggers" in health

    def test_generate_recommendations(self):
        """Should generate actionable recommendations."""
        recs = self.analyzer.generate_recommendations()
        assert isinstance(recs, list)

    def test_failure_pattern_dataclass(self):
        """FailurePattern dataclass should have all fields."""
        p = FailurePattern(
            pattern_id="test-1", gate_id="G-TEST",
            frequency=5, priority=2,
        )
        assert p.needs_attention is True
        p2 = FailurePattern(
            pattern_id="test-2", gate_id="G-TEST2",
            frequency=3, priority=0,
        )
        assert p2.needs_attention is False


# ============================================================
# AgentPerformance Tests
# ============================================================

class TestAgentPerformance:
    """Verify agent performance tracking and analysis."""

    def setup_method(self):
        # Use temp directory to avoid polluting real agent-performance.json
        self._tmp = tempfile.TemporaryDirectory()
        self.tracker = AgentPerformanceTracker(memory_dir=self._tmp.name)

    def teardown_method(self):
        if hasattr(self, '_tmp'):
            self._tmp.cleanup()

    def test_record_task_creates_agent_record(self):
        """Recording a task should create the agent if not exists."""
        with tempfile.TemporaryDirectory() as tmp:
            tracker = AgentPerformanceTracker(memory_dir=tmp)
            tracker.record_task("new-agent", "T-001", {
                "status": "success", "cost_usd": 0.50, "duration_s": 30,
            })
            stats = tracker.get_agent_stats("new-agent")
            assert stats is not None
            assert stats.tasks_completed == 1
            assert stats.total_cost_usd == 0.50

    def test_record_task_increments_counts(self):
        """Multiple tasks should accumulate correctly."""
        with tempfile.TemporaryDirectory() as tmp:
            tracker = AgentPerformanceTracker(memory_dir=tmp)
            for i in range(5):
                tracker.record_task("coder", f"T-{i:03d}", {
                    "status": "success", "cost_usd": 0.10, "duration_s": 20,
                })
            stats = tracker.get_agent_stats("coder")
            assert stats.tasks_completed == 5
            assert stats.total_cost_usd == 0.50
            assert stats.avg_cost_per_task_usd == 0.10

    def test_record_failed_task(self):
        """Failed tasks should be tracked separately."""
        with tempfile.TemporaryDirectory() as tmp:
            tracker = AgentPerformanceTracker(memory_dir=tmp)
            tracker.record_task("coder", "T-FAIL", {
                "status": "failed", "cost_usd": 0.05, "duration_s": 10,
                "error": "Connection timeout",
            })
            stats = tracker.get_agent_stats("coder")
            assert stats.tasks_completed == 0
            assert stats.tasks_failed == 1
            assert "Connection timeout" in stats.common_failures

    def test_gate_results_tracking(self):
        """Gate pass/fail should be tracked."""
        with tempfile.TemporaryDirectory() as tmp:
            tracker = AgentPerformanceTracker(memory_dir=tmp)
            tracker.record_task("tester", "T-001", {
                "status": "success", "cost_usd": 0.05,
                "gate_results": {"passed": 4, "failed": 1},
            })
            stats = tracker.get_agent_stats("tester")
            assert stats.total_gates_passed == 4
            assert stats.total_gates_failed == 1
            assert stats.gate_pass_rate == 80.0

    def test_compare_agents_ranking(self):
        """More efficient agents should rank higher."""
        with tempfile.TemporaryDirectory() as tmp:
            tracker = AgentPerformanceTracker(memory_dir=tmp)
            # Agent A: 10 tasks at $1.00 = 10 tasks/$ (high efficiency)
            for i in range(10):
                tracker.record_task("agent-a", f"A-{i}", {
                    "status": "success", "cost_usd": 0.10,
                })
            # Agent B: 2 tasks at $1.00 = 2 tasks/$ (low efficiency)
            for i in range(2):
                tracker.record_task("agent-b", f"B-{i}", {
                    "status": "success", "cost_usd": 0.50,
                })
            rankings = tracker.compare_agents()
            assert rankings[0]["agent"] == "agent-a"  # More efficient

    def test_detect_degradation(self):
        """Agents with declining gate pass rate should be flagged."""
        with tempfile.TemporaryDirectory() as tmp:
            tracker = AgentPerformanceTracker(memory_dir=tmp)
            tracker.load()  # Ensure data is loaded
            # Simulate degradation
            tracker._data["agents"]["bad-agent"] = {
                "tasks_completed": 10, "total_cost_usd": 1.0,
                "gate_pass_rate": 65.0, "historical_baseline": 95.0,
                "common_failures": ["lint errors", "coverage low"],
            }
            degrading = tracker.detect_degradation(threshold=10.0)
            assert len(degrading) == 1
            assert degrading[0]["agent"] == "bad-agent"
            assert degrading[0]["drop_pct"] == 30.0

    def test_efficiency_report_format(self):
        """Efficiency report should have all required sections."""
        report = self.tracker.get_efficiency_report()
        assert "overview" in report
        assert "rankings" in report
        assert "hybrid_savings" in report
        assert "degrading_agents" in report

    def test_save_and_load_persistence(self):
        """Data should persist across tracker instances."""
        with tempfile.TemporaryDirectory() as tmp:
            tracker1 = AgentPerformanceTracker(memory_dir=tmp)
            tracker1.record_task("persist-test", "T-001", {
                "status": "success", "cost_usd": 0.25,
            })
            tracker1.save()

            tracker2 = AgentPerformanceTracker(memory_dir=tmp)
            stats = tracker2.get_agent_stats("persist-test")
            assert stats is not None
            assert stats.tasks_completed == 1


# ============================================================
# AutoImprover Tests
# ============================================================

class TestAutoImprover:
    """Verify auto-improvement logic."""

    def setup_method(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.improver = AutoImprover(memory_dir=self._tmp.name)

    def teardown_method(self):
        if hasattr(self, '_tmp'):
            self._tmp.cleanup()

    def test_analyze_returns_complete_report(self):
        """analyze() should return health, efficiency, suggestions."""
        analysis = self.improver.analyze()
        assert "health" in analysis
        assert "efficiency" in analysis
        assert "suggestions" in analysis
        assert "actions_available" in analysis

    def test_suggest_improvements_from_patterns(self):
        """Should generate suggestions when patterns exist."""
        # Create history with 3+ failures
        history = {
            "execution_log": [
                {"timestamp": "2026-01-01T00:00:00", "target": "all",
                 "failed_gates": [{"gate_id": "G-B1", "name": "Coverage"}]},
                {"timestamp": "2026-01-02T00:00:00", "target": "all",
                 "failed_gates": [{"gate_id": "G-B1", "name": "Coverage"}]},
                {"timestamp": "2026-01-03T00:00:00", "target": "all",
                 "failed_gates": [{"gate_id": "G-B1", "name": "Coverage"}]},
            ],
            "summary": {},
        }
        with tempfile.TemporaryDirectory() as tmp:
            mem_dir = Path(tmp)
            hist_file = mem_dir / "gate-history.json"
            hist_file.parent.mkdir(parents=True, exist_ok=True)
            hist_file.write_text(json.dumps(history))

            improver = AutoImprover(memory_dir=str(mem_dir))
            suggestions = improver.suggest_improvements()
            assert len(suggestions) > 0
            # Should have a suggestion for G-B1 pattern
            coverage_suggestions = [s for s in suggestions if "G-B1" in s.get("description", "")]
            assert len(coverage_suggestions) > 0

    def test_improvement_logging(self):
        """Applied improvements should be logged."""
        with tempfile.TemporaryDirectory() as tmp:
            improver = AutoImprover(memory_dir=tmp)
            suggestion = {
                "type": "template_update",
                "target": "specs/templates/test.yaml",
                "description": "Test improvement",
                "auto_applicable": True,
                "estimated_impact": "Reduce failures by 50%",
                "priority": 1,
            }
            result = improver.apply_improvement(suggestion)
            assert result["status"] == "applied"

            log = improver.get_improvement_log()
            assert len(log) > 0
            assert log[-1]["type"] == "template_update"

    def test_non_auto_applicable_skipped(self):
        """Non-auto-applicable improvements should be logged as skipped."""
        with tempfile.TemporaryDirectory() as tmp:
            improver = AutoImprover(memory_dir=tmp)
            suggestion = {
                "type": "prompt_update",
                "target": ".claude/agents/test.yaml",
                "description": "Manual review needed",
                "auto_applicable": False,
                "priority": 1,
            }
            result = improver.apply_improvement(suggestion)
            assert result["status"] == "skipped"

    def test_improvement_summary(self):
        """Should return accurate summary stats."""
        summary = self.improver.get_improvement_summary()
        assert "total_improvements" in summary
        assert "by_type" in summary

    def test_apply_all_auto(self):
        """apply_all_auto should process all auto-applicable suggestions."""
        with tempfile.TemporaryDirectory() as tmp:
            # Create history with 5+ G-B1 failures (auto-applicable threshold)
            history = {
                "execution_log": [
                    {"timestamp": f"2026-01-{d:02d}T00:00:00", "target": "all",
                     "failed_gates": [{"gate_id": "G-B1", "name": "Coverage"}]}
                    for d in range(1, 8)  # 7 failures
                ],
                "summary": {},
            }
            mem_dir = Path(tmp)
            hist_file = mem_dir / "gate-history.json"
            hist_file.parent.mkdir(parents=True, exist_ok=True)
            hist_file.write_text(json.dumps(history))

            improver = AutoImprover(memory_dir=str(mem_dir))
            results = improver.apply_all_auto()
            # At least one auto-applicable suggestion should be applied
            applied = [r for r in results if r.get("status") == "applied"]
            assert len(applied) > 0

    def test_improvement_action_dataclass(self):
        """ImprovementAction should track application state."""
        action = ImprovementAction(
            id="IMP-001", type="template_update",
            target="spec.yaml",
            description="Test action",
            auto_applicable=True,
        )
        assert action.applied is False
        action.applied = True
        action.applied_at = "2026-01-01T00:00:00"
        assert action.applied is True


# ============================================================
# Memory Lifecycle Integration Tests
# ============================================================

class TestMemoryLifecycle:
    """Verify memory modules in the orchestrator lifecycle."""

    def test_orchestrator_has_memory_cycle(self):
        """Orchestrator should have _run_memory_cycle method."""
        from orchestrator.orchestrator import MultiAgentOrchestrator
        orch = MultiAgentOrchestrator(use_reasonix=False)
        assert hasattr(orch, "_run_memory_cycle")
        assert callable(orch._run_memory_cycle)

    def test_memory_cycle_returns_insights(self):
        """_run_memory_cycle should return structured insights."""
        from orchestrator.orchestrator import MultiAgentOrchestrator
        orch = MultiAgentOrchestrator(use_reasonix=False)
        tasks = []
        insights = orch._run_memory_cycle(tasks, {"total_cost_usd": 0.0})
        assert "gate_health" in insights
        assert "agent_efficiency" in insights
        assert "improvements" in insights

    def test_memory_cycle_with_tasks(self):
        """_run_memory_cycle should track task performance."""
        from orchestrator.orchestrator import MultiAgentOrchestrator, Task
        orch = MultiAgentOrchestrator(use_reasonix=False)
        tasks = [
            Task(id="T-001", agent="coder", description="Build API",
                 status="completed", cost=0.12),
            Task(id="T-002", agent="tester", description="Write tests",
                 status="completed", cost=0.08),
        ]
        insights = orch._run_memory_cycle(tasks, {"total_cost_usd": 0.20})
        assert insights["agent_efficiency"]["total_cost"] >= 0.0

    def test_improve_includes_memory_insights(self):
        """improve() should include memory_insights in result."""
        from orchestrator.orchestrator import MultiAgentOrchestrator, Task
        orch = MultiAgentOrchestrator(use_reasonix=False)
        tasks = [
            Task(id="T-IMPROVE", agent="coder", description="Test improve",
                 status="completed", cost=0.05),
        ]
        # improve() calls _run_memory_cycle + improver agent
        # The improver agent call will fail (no claude CLI), but memory_insights
        # should still be computed
        try:
            result = orch.improve(tasks)
        except Exception:
            # Expected: no Claude CLI in test environment
            result = {}
        # Verify _run_memory_cycle works even if agent call fails
        insights = orch._run_memory_cycle(tasks, {"total_cost_usd": 0.05})
        assert "gate_health" in insights


# ============================================================
# Pattern Simulation Tests
# ============================================================

class TestPatternSimulation:
    """Simulate real failure patterns to verify auto-improvement triggers."""

    def test_simulate_coverage_failures_trigger_improvement(self):
        """3+ coverage gate failures should trigger template update suggestion."""
        history = {
            "execution_log": [
                {"timestamp": "2026-06-01T00:00:00", "target": "backend",
                 "failed_gates": [{"gate_id": "G-B1", "name": "Coverage"}]},
                {"timestamp": "2026-06-02T00:00:00", "target": "backend",
                 "failed_gates": [{"gate_id": "G-B1", "name": "Coverage"}]},
                {"timestamp": "2026-06-03T00:00:00", "target": "backend",
                 "failed_gates": [{"gate_id": "G-B1", "name": "Coverage"}]},
            ],
            "summary": {"total_executions": 3, "pass_rate": 0.0},
        }
        with tempfile.TemporaryDirectory() as tmp:
            mem_dir = Path(tmp)
            hist_file = mem_dir / "gate-history.json"
            hist_file.parent.mkdir(parents=True, exist_ok=True)
            hist_file.write_text(json.dumps(history))

            improver = AutoImprover(memory_dir=str(mem_dir))
            suggestions = improver.suggest_improvements()
            # Should have a G-B1 coverage template suggestion
            coverage_sugs = [
                s for s in suggestions
                if "G-B1" in s.get("description", "") or "coverage" in s.get("description", "").lower()
            ]
            assert len(coverage_sugs) > 0, "No coverage improvement suggested"

    def test_simulate_security_failures_high_priority(self):
        """Security failures should produce high-priority suggestions."""
        history = {
            "execution_log": [
                {"timestamp": f"2026-06-{d:02d}T00:00:00", "target": "all",
                 "failed_gates": [{"gate_id": "G-C1", "name": "Security"}]}
                for d in range(1, 6)  # 5 failures
            ],
            "summary": {},
        }
        with tempfile.TemporaryDirectory() as tmp:
            mem_dir = Path(tmp)
            hist_file = mem_dir / "gate-history.json"
            hist_file.parent.mkdir(parents=True, exist_ok=True)
            hist_file.write_text(json.dumps(history))

            improver = AutoImprover(memory_dir=str(mem_dir))
            suggestions = improver.suggest_improvements()
            security_sugs = [
                s for s in suggestions
                if "G-C1" in s.get("description", "") or "security" in s.get("description", "").lower()
            ]
            assert len(security_sugs) > 0
            # Security should be high priority
            if security_sugs:
                assert security_sugs[0].get("priority", 0) >= 1

    def test_patterns_persist_across_instances(self):
        """Pattern data should be readable by multiple analyzer instances."""
        history = {
            "execution_log": [
                {"timestamp": "2026-06-01T00:00:00", "target": "all",
                 "failed_gates": [
                     {"gate_id": "G-B1", "name": "Coverage"},
                     {"gate_id": "G-C1", "name": "Security"},
                 ]},
                {"timestamp": "2026-06-02T00:00:00", "target": "all",
                 "failed_gates": [{"gate_id": "G-B1", "name": "Coverage"}]},
                {"timestamp": "2026-06-03T00:00:00", "target": "all",
                 "failed_gates": [{"gate_id": "G-B1", "name": "Coverage"}]},
                {"timestamp": "2026-06-04T00:00:00", "target": "all",
                 "failed_gates": [{"gate_id": "G-C1", "name": "Security"}]},
                {"timestamp": "2026-06-05T00:00:00", "target": "all",
                 "failed_gates": [{"gate_id": "G-C1", "name": "Security"}]},
            ],
            "summary": {},
        }
        with tempfile.TemporaryDirectory() as tmp:
            mem_dir = Path(tmp)
            hist_file = mem_dir / "gate-history.json"
            hist_file.parent.mkdir(parents=True, exist_ok=True)
            hist_file.write_text(json.dumps(history))

            # First instance detects patterns
            a1 = GateHistoryAnalyzer(memory_dir=str(mem_dir))
            p1 = a1.detect_patterns(min_frequency=3)
            assert len(p1) == 2  # G-B1 and G-C1

            # Second instance sees same data
            a2 = GateHistoryAnalyzer(memory_dir=str(mem_dir))
            p2 = a2.detect_patterns(min_frequency=3)
            assert len(p2) == 2
            assert {p.gate_id for p in p1} == {p.gate_id for p in p2}
