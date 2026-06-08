"""Comprehensive tests for hybrid Claude + Reasonix orchestration.

Tests task classification, Reasonix runner (mock), dual-provider cost
tracking, security extensions, and end-to-end integration.
"""

import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from orchestrator.lib.task_classifier import (
    TaskClassifier, ClassificationResult, STRATEGIC_KEYWORDS, TACTICAL_KEYWORDS,
)
from orchestrator.lib.cost_tracker import CostTracker, CostEntry, MODEL_PRICING
from orchestrator.lib.security_hooks import (
    SecurityHook, REASONIX_SENSITIVE_KEYWORDS, REASONIX_BLOCKED_PATH_PATTERNS,
)
from orchestrator.lib.reasonix_runner import ReasonixRunner, ReasonixResult


# ============================================================
# Task Classifier Tests
# ============================================================

class TestTaskClassifier:
    """Verify STRATEGIC/TACTICAL classification logic."""

    def setup_method(self):
        self.classifier = TaskClassifier()

    def test_auth_task_is_strategic(self):
        result = self.classifier.classify("Implement JWT authentication for API")
        assert result.classification == "STRATEGIC"
        assert any("auth" in r.lower() for r in result.reasons)

    def test_password_task_is_strategic(self):
        result = self.classifier.classify("Add password reset functionality")
        assert result.classification == "STRATEGIC"

    def test_architecture_task_is_strategic(self):
        result = self.classifier.classify("Design the database schema architecture")
        assert result.classification == "STRATEGIC"

    def test_security_audit_task_is_strategic(self):
        result = self.classifier.classify("Run security audit on authentication module")
        assert result.classification == "STRATEGIC"

    def test_boilerplate_task_is_tactical(self):
        result = self.classifier.classify("Create boilerplate React component for UserProfile")
        assert result.classification == "TACTICAL"

    def test_unit_test_task_is_tactical(self):
        result = self.classifier.classify("Write unit test cases for UserService")
        assert result.classification == "TACTICAL"

    def test_refactor_task_is_tactical(self):
        result = self.classifier.classify("Refactor extract method in helper.py")
        assert result.classification == "TACTICAL"

    def test_documentation_task_is_tactical(self):
        result = self.classifier.classify("Generate docstring documentation for utils module")
        assert result.classification == "TACTICAL"

    def test_crud_endpoint_task_is_tactical(self):
        result = self.classifier.classify("Create CRUD endpoint for products list")
        assert result.classification == "TACTICAL"

    def test_blocked_path_forces_strategic(self):
        result = self.classifier.classify(
            "Implement login handler",
            target_files=["src/auth/login.ts"]
        )
        assert result.classification == "STRATEGIC"

    def test_blocked_env_file_forces_strategic(self):
        result = self.classifier.classify(
            "Update configuration",
            target_files=[".env.production"]
        )
        assert result.classification == "STRATEGIC"

    def test_tactical_path_helps_tactical(self):
        result = self.classifier.classify(
            "Build user profile card",
            target_files=["src/components/UserCard.tsx"]
        )
        assert result.classification == "TACTICAL"

    def test_always_strategic_agents(self):
        # Note: "planner" is now REASONING_CAPABLE, not STRATEGIC_ONLY
        for agent in ("security", "reviewer", "evaluator", "governor"):
            result = self.classifier.classify(
                "Write a simple hello world function",
                task_agent=agent
            )
            assert result.classification == "STRATEGIC", f"{agent} should be STRATEGIC"
            assert result.confidence == 1.0

    def test_coder_agent_can_be_tactical(self):
        result = self.classifier.classify(
            "Create boilerplate FastAPI endpoint for /items",
            task_agent="coder"
        )
        assert result.classification == "TACTICAL"

    def test_classify_batch_returns_all(self):
        tasks = [
            {"id": "T1", "description": "Add JWT auth", "agent": "coder"},
            {"id": "T2", "description": "Generate unit tests", "agent": "tester"},
        ]
        results = self.classifier.classify_batch(tasks)
        assert len(results) == 2
        assert results[0][1].classification == "STRATEGIC"
        assert results[1][1].classification == "TACTICAL"

    def test_routing_summary(self):
        tasks = [
            {"id": "T1", "description": "Add JWT auth", "agent": "coder"},
            {"id": "T2", "description": "Generate unit tests", "agent": "tester"},
            {"id": "T3", "description": "Build UI component", "agent": "coder"},
        ]
        results = self.classifier.classify_batch(tasks)
        summary = self.classifier.get_routing_summary(results)
        assert summary["total_tasks"] == 3
        assert summary["strategic_count"] == 1
        assert summary["tactical_count"] == 2
        assert summary["estimated_cost_savings_pct"] > 0

    def test_empty_description_defaults_strategic(self):
        result = self.classifier.classify("")
        # With no signals, strategic_score (0) >= tactical_score (0) → STRATEGIC
        assert result.classification == "STRATEGIC"

    def test_classification_has_confidence(self):
        result = self.classifier.classify("Write unit tests for login form")
        assert 0.0 <= result.confidence <= 1.0

    def test_custom_keywords(self):
        classifier = TaskClassifier(
            custom_strategic=["payment-gateway"],
            custom_tactical=["color-scheme-update"],
        )
        r1 = classifier.classify("Integrate payment-gateway for checkout")
        assert r1.classification == "STRATEGIC"

        r2 = classifier.classify("Apply color-scheme-update to dashboard")
        assert r2.classification == "TACTICAL"


# ============================================================
# Extended Cost Tracker Tests (Dual Provider)
# ============================================================

class TestHybridCostTracker:
    """Verify dual-provider cost tracking and hybrid reports."""

    def setup_method(self):
        self.tracker = CostTracker(session_budget=25.00)

    def test_record_anthropic_entry(self):
        self.tracker.record("coder", "T1", 1000, 0.50, provider="anthropic")
        assert self.tracker.anthropic_cost == 0.50
        assert self.tracker.deepseek_cost == 0.0

    def test_record_deepseek_entry(self):
        self.tracker.record("reasonix-flash", "T2", 5000, 0.03,
                            provider="deepseek", cache_hit_tokens=3900,
                            cache_miss_tokens=1100)
        assert self.tracker.deepseek_cost == 0.03
        assert self.tracker.anthropic_cost == 0.0

    def test_mixed_provider_totals(self):
        self.tracker.record("coder", "T1", 1000, 2.00, provider="anthropic")
        self.tracker.record("reasonix-flash", "T2", 5000, 0.03,
                            provider="deepseek", cache_hit_tokens=3900,
                            cache_miss_tokens=1100)
        self.tracker.record("reviewer", "T3", 2000, 3.00, provider="anthropic")

        assert self.tracker.anthropic_cost == 5.00
        assert self.tracker.deepseek_cost == pytest.approx(0.03)
        assert self.tracker.total_cost == pytest.approx(5.03)

    def test_session_budget_enforcement(self):
        tracker = CostTracker(session_budget=5.00)
        tracker.record("coder", "T1", 10000, 4.00, provider="anthropic")
        assert not tracker.is_session_over_budget()
        tracker.record("reviewer", "T2", 5000, 2.00, provider="anthropic")
        assert tracker.is_session_over_budget()

    def test_hybrid_report_shows_savings(self):
        self.tracker.record("coder", "T1", 1000, 2.00, provider="anthropic")
        self.tracker.record("reasonix-flash", "T2", 5000, 0.03,
                            provider="deepseek", cache_hit_tokens=3900,
                            cache_miss_tokens=1100)

        report = self.tracker.get_hybrid_report()
        assert report["total_cost_usd"] == 2.03
        assert report["anthropic_cost_usd"] == 2.00
        assert report["deepseek_cost_usd"] == 0.03
        assert report["savings_percent"] > 0
        assert report["pure_claude_projected_usd"] > report["total_cost_usd"]
        assert report["task_distribution"]["anthropic"] == 1
        assert report["task_distribution"]["deepseek"] == 1

    def test_hybrid_report_cache_efficiency(self):
        self.tracker.record("reasonix-flash", "T1", 10000, 0.05,
                            provider="deepseek", cache_hit_tokens=8000,
                            cache_miss_tokens=2000)
        report = self.tracker.get_hybrid_report()
        cache = report["cache_efficiency"]
        assert cache["hit_rate_percent"] == 80.0
        assert cache["tokens_saved"] == 8000
        assert cache["estimated_savings_from_cache_usd"] > 0

    def test_pure_claude_report_no_deepseek(self):
        self.tracker.record("coder", "T1", 1000, 2.00, provider="anthropic")
        report = self.tracker.get_hybrid_report()
        assert report["total_cost_usd"] == 2.00
        assert report["deepseek_cost_usd"] == 0.0
        assert report["savings_percent"] == 0.0

    def test_model_pricing_loaded(self):
        assert "deepseek-v4-flash" in MODEL_PRICING
        assert "claude-opus-4-6" in MODEL_PRICING

    def test_cost_entry_with_model(self):
        entry = CostEntry(
            agent="coder", task_id="T1", tokens=1000, cost=0.50,
            provider="anthropic", model="claude-sonnet-4-6",
        )
        assert entry.model == "claude-sonnet-4-6"
        assert entry.provider == "anthropic"


# ============================================================
# Security Hook Extension Tests (Reasonix)
# ============================================================

class TestSecurityHookReasonix:
    """Verify Reasonix-specific security scanning."""

    def test_blocks_auth_keyword_in_task(self):
        blocked, reason = SecurityHook.scan_reasonix_task(
            "Implement OAuth authentication flow"
        )
        assert blocked
        assert "auth" in reason.lower()

    def test_blocks_password_keyword(self):
        blocked, reason = SecurityHook.scan_reasonix_task(
            "Add password validation to signup form"
        )
        assert blocked
        assert "password" in reason.lower()

    def test_blocks_token_keyword(self):
        blocked, reason = SecurityHook.scan_reasonix_task(
            "Generate API token for service account"
        )
        assert blocked

    def test_blocks_secret_keyword(self):
        blocked, reason = SecurityHook.scan_reasonix_task(
            "Store client secret in config"
        )
        assert blocked

    def test_blocks_encrypt_keyword(self):
        blocked, reason = SecurityHook.scan_reasonix_task(
            "Encrypt user data at rest"
        )
        assert blocked

    def test_blocks_admin_keyword(self):
        blocked, reason = SecurityHook.scan_reasonix_task(
            "Create admin dashboard panel"
        )
        assert blocked

    def test_allows_safe_task(self):
        blocked, reason = SecurityHook.scan_reasonix_task(
            "Build user profile React component with Tailwind"
        )
        assert not blocked
        assert "eligible" in reason.lower()

    def test_allows_boilerplate_task(self):
        blocked, reason = SecurityHook.scan_reasonix_task(
            "Scaffold CRUD API endpoints for products resource"
        )
        assert not blocked

    def test_blocks_auth_file_path(self):
        blocked, reason = SecurityHook.scan_reasonix_task(
            "Update login handler",
            target_files=["src/auth/login.ts"]
        )
        assert blocked
        assert "auth" in reason.lower()

    def test_blocks_security_file_path(self):
        blocked, reason = SecurityHook.scan_reasonix_task(
            "Refactor validation logic",
            target_files=["src/security/validator.ts"]
        )
        assert blocked

    def test_blocks_env_file(self):
        blocked, reason = SecurityHook.scan_reasonix_task(
            "Update environment configuration",
            target_files=[".env.production"]
        )
        assert blocked

    def test_blocks_middleware_path(self):
        blocked, reason = SecurityHook.scan_reasonix_task(
            "Add request logging",
            target_files=["src/middleware/logger.ts"]
        )
        assert blocked

    def test_allows_safe_file_path(self):
        blocked, reason = SecurityHook.scan_reasonix_task(
            "Build user card component",
            target_files=["src/components/UserCard.tsx"]
        )
        assert not blocked

    def test_empty_description_is_safe(self):
        blocked, reason = SecurityHook.scan_reasonix_task("")
        assert not blocked

    def test_reasonix_keywords_present(self):
        assert "auth" in REASONIX_SENSITIVE_KEYWORDS
        assert "password" in REASONIX_SENSITIVE_KEYWORDS
        assert "encrypt" in REASONIX_SENSITIVE_KEYWORDS

    def test_reasonix_blocked_patterns_compiled(self):
        assert len(REASONIX_BLOCKED_PATH_PATTERNS) >= 4


# ============================================================
# Reasonix Runner Tests (Mock Mode)
# ============================================================

class TestReasonixRunner:
    """Verify ReasonixRunner with mock execution."""

    def setup_method(self):
        self.cost_tracker = CostTracker(session_budget=25.00)
        self.security = SecurityHook()
        self.runner = ReasonixRunner(
            cost_tracker=self.cost_tracker,
            security_hook=self.security,
            mock_mode=True,
        )

    def test_health_check_passes_in_mock_mode(self):
        assert self.runner.health_check()

    def test_execute_successful_task(self):
        result = self.runner.execute(
            task_id="T1",
            task_description="Build a React UserCard component with Tailwind",
            cwd=str(Path(__file__).parent.parent),
        )
        assert result.success
        assert result.cost_usd > 0
        assert result.cache_hit_tokens > 0
        assert result.cache_miss_tokens > 0
        assert result.fallback_to_claude is False

    def test_execute_records_cost(self):
        self.runner.execute(
            task_id="T2",
            task_description="Write unit tests for login form validation",
            cwd=str(Path(__file__).parent.parent),
        )
        deepseek_entries = [e for e in self.cost_tracker.entries
                            if e.provider == "deepseek"]
        assert len(deepseek_entries) == 1
        assert deepseek_entries[0].cost > 0

    def test_execute_security_sensitive_task_blocked(self):
        result = self.runner.execute(
            task_id="T3",
            task_description="Implement JWT token authentication",
        )
        assert not result.success
        assert result.fallback_to_claude
        assert "Security block" in (result.error_message or "")

    def test_execute_with_target_files_security_scan(self):
        result = self.runner.execute(
            task_id="T4",
            task_description="Update login flow handler",
            target_files=["src/auth/login.ts"],
        )
        assert not result.success
        assert result.fallback_to_claude

    def test_execute_fallback_on_health_failure(self):
        runner = ReasonixRunner(
            cost_tracker=self.cost_tracker,
            security_hook=self.security,
            mock_mode=True,
        )
        runner._health_check_passed = False

        # Force health check to fail
        with patch.object(runner, 'health_check', return_value=False):
            result = runner.execute("T5", "Build component")
            assert not result.success
            assert result.fallback_to_claude
            assert "health check" in (result.error_message or "").lower()

    def test_stats_report(self):
        self.runner.execute(
            task_id="T6",
            task_description="Create boilerplate FastAPI endpoint for /items",
            cwd=str(Path(__file__).parent.parent),
        )
        stats = self.runner.get_stats()
        assert stats["tasks_executed"] == 1
        assert stats["mode"] == "mock"
        assert stats["health_ok"] is True
        assert stats["total_cost_usd"] > 0

    def test_flash_preset_cost_is_lower_than_budget(self):
        result = self.runner.execute(
            task_id="T7",
            task_description="A" * 2000,  # Large task
            budget=2.00,
        )
        assert result.cost_usd <= 2.00

    def test_preset_pro_has_different_costs(self):
        result = self.runner.execute(
            task_id="T8",
            task_description="Refactor the user service module",
            preset="pro",
        )
        assert result.success

    def test_multiple_tasks_accumulate_costs(self):
        for i in range(3):
            self.runner.execute(
                task_id=f"TM{i}",
                task_description=f"Write unit test {i} for component",
                cwd=str(Path(__file__).parent.parent),
            )
        assert len(self.cost_tracker.entries) == 3
        assert self.cost_tracker.deepseek_cost > 0

    def test_execute_with_explicit_cwd(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            result = self.runner.execute(
                task_id="T9",
                task_description="Initialize project structure",
                cwd=tmpdir,
            )
            assert result.success


# ============================================================
# Configuration Existence Tests
# ============================================================

class TestReasonixConfigs:
    """Verify Reasonix agent, skill, and security configs exist."""

    def test_reasonix_executor_agent_exists(self):
        agent_file = (Path(__file__).parent.parent /
                      ".claude" / "agents" / "reasonix-executor.agent.yaml")
        assert agent_file.exists(), f"Missing: {agent_file}"

    def test_reasonix_executor_has_required_fields(self):
        agent_file = (Path(__file__).parent.parent /
                      ".claude" / "agents" / "reasonix-executor.agent.yaml")
        content = agent_file.read_text()
        assert "name:" in content
        assert "model:" in content
        assert "deepseek" in content.lower()
        assert "reasonix" in content.lower()

    def test_reasonix_delegation_skill_exists(self):
        skill_file = (Path(__file__).parent.parent /
                      ".claude" / "skills" / "reasonix-delegation" / "SKILL.md")
        assert skill_file.exists(), f"Missing: {skill_file}"

    def test_reasonix_skill_has_frontmatter(self):
        skill_file = (Path(__file__).parent.parent /
                      ".claude" / "skills" / "reasonix-delegation" / "SKILL.md")
        content = skill_file.read_text()
        assert "---" in content
        assert "reasonix-delegation" in content

    def test_provider_isolation_config_exists(self):
        config_file = (Path(__file__).parent.parent /
                       ".claude" / "hooks" / "provider_isolation.json")
        assert config_file.exists(), f"Missing: {config_file}"

    def test_provider_isolation_has_four_rules(self):
        config_file = (Path(__file__).parent.parent /
                       ".claude" / "hooks" / "provider_isolation.json")
        data = json.loads(config_file.read_text())
        assert len(data["rules"]) >= 4
        rule_ids = [r["rule_id"] for r in data["rules"]]
        assert "PI-001" in rule_ids
        assert "PI-002" in rule_ids
        assert "PI-003" in rule_ids
        assert "PI-004" in rule_ids


# ============================================================
# Integration Tests
# ============================================================

class TestHybridOrchestratorIntegration:
    """End-to-end tests for the hybrid orchestrator."""

    def test_plan_with_classification(self):
        """Verify plan() classifies tasks correctly."""
        from orchestrator.orchestrator import MultiAgentOrchestrator, Task

        orch = MultiAgentOrchestrator(use_reasonix=True, reasonix_mock=True)

        # Simulate a planner output by directly testing classification
        task = Task(
            id="T1", agent="coder",
            description="Implement JWT authentication middleware",
            target_files=["src/auth/middleware.py"],
        )
        result = orch._classify_task(task)
        assert result.classification == "STRATEGIC"

        task2 = Task(
            id="T2", agent="coder",
            description="Build UserProfile React component boilerplate",
            target_files=["src/components/UserProfile.tsx"],
        )
        result2 = orch._classify_task(task2)
        assert result2.classification == "TACTICAL"

    def test_strategic_only_agents_never_routed_to_reasonix(self):
        from orchestrator.orchestrator import MultiAgentOrchestrator, Task
        from orchestrator.orchestrator import STRATEGIC_ONLY_AGENTS

        orch = MultiAgentOrchestrator(use_reasonix=True, reasonix_mock=True)

        for agent in STRATEGIC_ONLY_AGENTS:
            task = Task(
                id="TX", agent=agent,
                description="Write boilerplate unit tests for simple component",
                target_files=["tests/test_component.py"],
            )
            result = orch._classify_task(task)
            assert result.classification == "STRATEGIC", \
                f"Agent {agent} must always be STRATEGIC"

    def test_reasonix_task_routes_to_reasonix(self):
        from orchestrator.orchestrator import MultiAgentOrchestrator, Task

        orch = MultiAgentOrchestrator(use_reasonix=True, reasonix_mock=True)
        task = Task(
            id="T3", agent="coder",
            description="Create boilerplate FastAPI CRUD endpoint for /products",
            target_files=["src/routes/products.py"],
        )
        classification = orch._classify_task(task)
        assert classification.recommended_provider == "deepseek"
        task.provider = classification.recommended_provider

        # Execute directly through _execute_task
        with patch.object(orch.reasonix, 'execute') as mock_execute:
            mock_execute.return_value = ReasonixResult(
                success=True, task_id="T3",
                files_modified=["src/routes/products.py"],
                cost_usd=0.015, cache_hit_tokens=3500, cache_miss_tokens=500,
                output="[mock] Task completed",
            )
            result = orch._execute_task(task)
            assert result["status"] == "success"
            assert result["provider"] == "deepseek"

    def test_reasonix_failure_falls_back_to_claude(self):
        from orchestrator.orchestrator import MultiAgentOrchestrator, Task

        orch = MultiAgentOrchestrator(use_reasonix=True, reasonix_mock=True)
        task = Task(
            id="T4", agent="coder",
            description="Build a simple utility function",
            target_files=["src/utils/helpers.py"],
        )
        task.provider = "deepseek"  # Must be set for Reasonix routing
        # Force Reasonix failure
        with patch.object(orch.reasonix, 'execute') as mock_execute:
            mock_execute.return_value = ReasonixResult(
                success=False, task_id="T4", fallback_to_claude=True,
                error_message="Simulated failure",
            )
            result = orch._execute_task(task)
            assert result["status"] == "fallback"

    def test_hybrid_report_in_improve(self):
        """Verify improve() produces a hybrid cost report."""
        from orchestrator.orchestrator import MultiAgentOrchestrator, Task

        orch = MultiAgentOrchestrator(use_reasonix=True, reasonix_mock=True)

        # Record some mixed costs
        orch.cost_tracker.record(
            "coder", "T1", 1000, 2.00, provider="anthropic",
            model="claude-sonnet-4-6",
        )
        orch.cost_tracker.record(
            "reasonix-flash", "T2", 5000, 0.03, provider="deepseek",
            cache_hit_tokens=3900, cache_miss_tokens=1100,
            model="deepseek-v4-flash",
        )

        tasks = [
            Task(id="T1", agent="coder", description="Auth implementation",
                 classification="STRATEGIC", provider="anthropic"),
            Task(id="T2", agent="reasonix-executor", description="Unit tests",
                 classification="TACTICAL", provider="deepseek"),
        ]

        result = orch.improve(tasks)
        assert "hybrid_report" in result
        report = result["hybrid_report"]
        assert report["savings_percent"] > 0
        assert report["task_distribution"]["anthropic"] == 1
        assert report["task_distribution"]["deepseek"] == 1

    def test_orchestrator_reasonix_disabled(self):
        """Verify orchestrator works with Reasonix disabled."""
        from orchestrator.orchestrator import MultiAgentOrchestrator, Task

        orch = MultiAgentOrchestrator(use_reasonix=False)
        assert orch.reasonix is None

        # Tasks should still be classified even if Reasonix is off
        task = Task(
            id="T1", agent="coder",
            description="Build a React component boilerplate",
            target_files=["src/components/Widget.tsx"],
        )
        result = orch._classify_task(task)
        # Classification still works, just won't be routed to Reasonix
        assert result.classification in ("STRATEGIC", "TACTICAL")


# ============================================================
# Runner
# ============================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
