"""End-to-end pipeline integration tests.

Tests the complete multi-agent workflow from spec generation through
code, gates, classification, and memory feedback. Validates that all
Phase 1-4 components work together correctly.

Pipeline tested:
    OpenSpec YAML → classify → spec-to-tasks → gate validation → memory feedback
"""

import json
import sys
import tempfile
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).parent.parent))

from orchestrator.lib.openspec_validator import OpenSpecValidator
from orchestrator.lib.task_classifier import TaskClassifier
from orchestrator.lib.spec_to_tasks import SpecToTasks
from orchestrator.lib.gate_runner import GateRunner, GateConfig, GateStatus
from orchestrator.lib.gate_history import GateHistoryAnalyzer
from orchestrator.lib.agent_performance import AgentPerformanceTracker
from orchestrator.lib.auto_improver import AutoImprover
from orchestrator.orchestrator import MultiAgentOrchestrator


# ============================================================
# Complete Pipeline Test
# ============================================================

class TestE2EPipeline:
    """Verify the complete end-to-end pipeline."""

    def test_full_pipeline_spec_to_memory(self):
        """Complete pipeline: spec → tasks → classify → gates → memory."""
        # 1. Create a valid OpenSpec
        spec = {
            "meta": {"id": "FEAT-E2E", "title": "E2E Test Feature", "author": "test",
                     "version": "1.0.0", "status": "draft"},
            "functional": {
                "user_stories": [
                    {"id": "US-001", "role": "user", "action": "upload avatar",
                     "benefit": "personalize profile",
                     "acceptance_criteria": ["Given valid file, when uploaded, then avatar updates"]}
                ],
                "api_endpoints": [
                    {"id": "API-001", "method": "POST", "path": "/api/v1/users/me/avatar",
                     "authentication": "required", "request": {},
                     "response": {"success": {"status": 200, "body": []},
                                  "errors": [{"status": 401, "code": "UNAUTHORIZED",
                                              "description": "No auth"}]}}
                ],
                "database_changes": [
                    {"type": "migration", "table": "users",
                     "operations": [{"type": "add_column", "column": {"name": "avatar_url"}}]}
                ],
                "frontend_components": [
                    {"id": "UI-001", "name": "AvatarUpload", "type": "client"}
                ],
            },
            "non_functional": {
                "performance": [{"metric": "latency", "target": "< 300", "measurement": "locust"}],
                "security": [{"requirement": "Validate file magic bytes", "verification": "code review"}],
                "maintainability": [{"requirement": "Coverage >= 85%"}],
            },
            "error_scenarios": [
                {"scenario": "DB down", "handling": "Return 503", "test": "Mock DB error"},
                {"scenario": "File too large", "handling": "Return 413", "test": "Upload 10MB file"},
            ],
        }

        # 2. Validate spec
        result = OpenSpecValidator.validate_dict(spec)
        assert result.is_valid, f"Spec invalid: {[i.message for i in result.issues]}"

        # 3. Generate tasks from spec
        generator = SpecToTasks()
        tasks = generator.generate_from_dict(spec)
        assert len(tasks) > 0, "No tasks generated from spec"

        # Verify task types
        task_ids = [t["id"] for t in tasks]
        assert any("-BE-" in tid for tid in task_ids), "Missing backend tasks"
        assert any("-DB-" in tid for tid in task_ids), "Missing DB tasks"
        assert any("-FE-" in tid for tid in task_ids), "Missing frontend tasks"
        assert any("-BT-" in tid for tid in task_ids), "Missing backend test tasks"

        # 4. Verify all tasks are classified
        for task in tasks:
            assert task["classification"], f"Task {task['id']} not classified"
            assert task["provider"], f"Task {task['id']} has no provider"

        # 5. Verify dependency ordering
        # DB tasks should have no dependencies
        db_tasks = [t for t in tasks if "-DB-" in t["id"]]
        for dt in db_tasks:
            assert dt["dependencies"] == [], f"DB task {dt['id']} should have no deps"

        # Backend tasks should depend on DB
        be_tasks = [t for t in tasks if "-BE-" in t["id"]]
        for bet in be_tasks:
            deps = bet.get("dependencies", [])
            assert any("-DB-" in d for d in deps), f"BE task {bet['id']} should depend on DB"

        # 6. Run spec validation gate
        runner = GateRunner()
        gate = GateConfig(
            id="G-S1", name="Spec Validation", command="echo ok && exit 0",
            category="quality", threshold="All specs valid",
        )
        gate_result = runner.run_single(gate)
        assert gate_result.status == GateStatus.PASSED

        # 7. Memory feedback
        with tempfile.TemporaryDirectory() as tmp:
            gh = GateHistoryAnalyzer(memory_dir=tmp)
            health = gh.get_health_report()
            assert "overview" in health

            ap = AgentPerformanceTracker(memory_dir=tmp)
            ap.record_task("coder", "FEAT-E2E-BE-01", {
                "status": "success", "cost_usd": 0.15, "duration_s": 45,
                "gate_results": {"passed": 4, "failed": 0},
            })
            stats = ap.get_agent_stats("coder")
            assert stats is not None and stats.tasks_completed == 1

            ai = AutoImprover(memory_dir=tmp)
            analysis = ai.analyze()
            assert "suggestions" in analysis

        print(f"E2E Pipeline PASSED: {len(tasks)} tasks generated and validated")

    def test_pipeline_with_real_template(self):
        """Test the pipeline with the actual api-endpoint template."""
        spec_path = Path("specs/templates/api-endpoint.yaml")
        assert spec_path.exists()

        with open(spec_path, "r") as f:
            spec = yaml.safe_load(f)

        # Template is a template, not a real spec — it has placeholders
        # Validate that the OpenSpec validator catches placeholder issues
        result = OpenSpecValidator.validate_dict(spec)
        # Templates are expected to have some errors (placeholder values)
        # but should have all required sections
        section_errors = [i for i in result.issues if i.field == "presence"]
        assert len(section_errors) == 0, "Template missing required sections"

        # Generate tasks (will work with placeholder values)
        generator = SpecToTasks()
        tasks = generator.generate_from_dict(spec)
        assert len(tasks) > 0

    def test_orchestrator_full_pipeline_components(self):
        """All pipeline components should be available in the orchestrator."""
        orch = MultiAgentOrchestrator(use_reasonix=False)
        assert hasattr(orch, "plan")
        assert hasattr(orch, "plan_from_spec")
        assert hasattr(orch, "run_gates")
        assert hasattr(orch, "_run_memory_cycle")
        assert hasattr(orch, "evaluate")
        assert hasattr(orch, "improve")
        assert hasattr(orch, "run")

    def test_classifier_used_in_full_pipeline(self):
        """Classifier should handle all task types from spec generation."""
        classifier = TaskClassifier()
        test_cases = [
            ("Implement POST /api/v1/avatar endpoint for user profile upload", None),
            ("Create database migration to add avatar_url column to users table", None),
            ("Build AvatarUpload component with drag-and-drop support", None),
            ("Write integration tests for avatar upload API covering all error scenarios", "tester"),
            ("Perform security audit on file upload endpoint", "security"),
        ]
        for desc, agent in test_cases:
            result = classifier.classify(desc, task_agent=agent)
            assert result.classification in ("STRATEGIC", "TACTICAL", "REASONING")
            assert result.complexity_score >= 0.0
            assert result.confidence > 0.0


# ============================================================
# Cross-Phase Integration Tests
# ============================================================

class TestCrossPhaseIntegration:
    """Verify Phase 1-4 modules work together."""

    def test_validator_gate_classifier_chain(self):
        """Phase 1 validator → Phase 2 gate → Phase 3 classifier chain."""
        # Phase 1: Validate a spec
        spec = {
            "meta": {"id": "INT-001", "title": "Integration", "author": "test",
                     "version": "1.0.0", "status": "draft"},
            "functional": {"user_stories": [], "api_endpoints": []},
            "non_functional": {"performance": [], "security": [{"requirement": "X", "verification": "Y"}],
                              "maintainability": []},
            "error_scenarios": [],
        }
        result = OpenSpecValidator.validate_dict(spec)
        assert result.is_valid, f"Spec should be valid: {[i.message for i in result.issues]}"

        # Phase 3: Classify tasks derived from spec
        classifier = TaskClassifier()
        r = classifier.classify("Generate OpenSpec for user avatar feature")
        assert r.classification in ("STRATEGIC", "TACTICAL", "REASONING")

        # Phase 2: Gate runner can execute a gate
        runner = GateRunner()
        gate = GateConfig(id="G-INT", name="Integration Gate",
                         command="echo passed", category="quality")
        gate_result = runner.run_single(gate)
        assert gate_result.status == GateStatus.PASSED

    def test_gate_memory_classifier_chain(self):
        """Phase 2 gates → Phase 4 memory → Phase 3 classifier feedback."""
        with tempfile.TemporaryDirectory() as tmp:
            mem_dir = Path(tmp)

            # Simulate gate execution history
            history = {
                "execution_log": [
                    {"timestamp": "2026-06-01T00:00:00", "target": "backend",
                     "failed_gates": [{"gate_id": "G-B1", "name": "Coverage"}]},
                    {"timestamp": "2026-06-02T00:00:00", "target": "backend",
                     "failed_gates": [{"gate_id": "G-B1", "name": "Coverage"}]},
                    {"timestamp": "2026-06-03T00:00:00", "target": "backend",
                     "failed_gates": [{"gate_id": "G-B1", "name": "Coverage"}]},
                ],
                "summary": {},
                "thresholds": {"auto_improve_trigger_count": 3},
            }
            hist_file = mem_dir / "gate-history.json"
            hist_file.parent.mkdir(parents=True, exist_ok=True)
            hist_file.write_text(json.dumps(history))

            # Phase 4: Detect patterns
            gh = GateHistoryAnalyzer(memory_dir=str(mem_dir))
            patterns = gh.detect_patterns(min_frequency=3)
            assert len(patterns) == 1
            assert patterns[0].gate_id == "G-B1"

            # Phase 4: Auto-improver suggests fixes
            ai = AutoImprover(memory_dir=str(mem_dir))
            suggestions = ai.suggest_improvements()
            assert any("G-B1" in s.get("description", "") for s in suggestions)

            # Phase 3: Classifier should still work normally
            classifier = TaskClassifier()
            r = classifier.classify("Add test coverage for API endpoints")
            assert r.classification in ("STRATEGIC", "TACTICAL", "REASONING")

    def test_memory_persistence_chain(self):
        """Phase 4 memory should persist across multiple 'sessions'."""
        with tempfile.TemporaryDirectory() as tmp:
            mem_dir = Path(tmp)

            # Session 1: Record some data
            ap1 = AgentPerformanceTracker(memory_dir=str(mem_dir))
            ap1.record_task("coder", "S1-001", {"status": "success", "cost_usd": 0.10})
            ap1.save()

            # Session 2: Same tracker sees previous data
            ap2 = AgentPerformanceTracker(memory_dir=str(mem_dir))
            stats = ap2.get_agent_stats("coder")
            assert stats is not None
            assert stats.tasks_completed >= 1

            # Session 3: Auto-improver uses accumulated data
            ai = AutoImprover(memory_dir=str(mem_dir))
            analysis = ai.analyze()
            assert "health" in analysis


# ============================================================
# Orchestrator Workflow Tests
# ============================================================

class TestOrchestratorWorkflow:
    """Verify orchestrator workflow components work together."""

    def test_orchestrator_plan_classify_workflow(self):
        """plan should classify all tasks generated."""
        orch = MultiAgentOrchestrator(use_reasonix=False)
        # Directly test task classification without calling Claude
        from orchestrator.orchestrator import Task
        task = Task(
            id="T-WF-001", agent="coder",
            description="Build a CRUD API endpoint for user profiles",
            target_files=["src/api/users.py"],
        )
        result = orch._classify_task(task)
        assert result.classification in ("STRATEGIC", "TACTICAL", "REASONING")
        assert result.recommended_provider in ("anthropic", "deepseek", "resonix")

    def test_orchestrator_gate_integration_in_run(self):
        """run_gates should be callable from orchestrator."""
        orch = MultiAgentOrchestrator(use_reasonix=False)
        report = orch.run_gates(target="all", fail_fast=True)
        assert report.summary["total"] > 0
        assert "passed" in report.summary

    def test_plan_from_spec_pipeline_integration(self):
        """plan_from_spec should generate fully classified tasks."""
        orch = MultiAgentOrchestrator(use_reasonix=False)
        spec_content = """meta:
  id: FEAT-WF
  title: Workflow Test
  author: test
  version: 1.0.0
  status: draft
functional:
  user_stories:
    - id: US-001
      role: user
      action: test
      benefit: verify
      acceptance_criteria:
        - Everything works
  api_endpoints:
    - id: API-001
      method: GET
      path: /api/v1/test
      authentication: required
      request: {}
      response:
        success:
          status: 200
          body: []
non_functional:
  performance:
    - metric: latency
      target: "< 100"
      measurement: locust
  security:
    - requirement: Validate
      verification: code review
  maintainability:
    - requirement: Coverage
error_scenarios:
  - scenario: Error
    handling: Handle
    test: Test handler
"""
        spec_path = Path("specs/_e2e_workflow_test.yaml")
        spec_path.parent.mkdir(parents=True, exist_ok=True)
        spec_path.write_text(spec_content)

        try:
            tasks = orch.plan_from_spec(str(spec_path))
            assert len(tasks) > 0
            for task in tasks:
                assert task.classification
                assert task.provider
        finally:
            if spec_path.exists():
                spec_path.unlink()

    def test_memory_cycle_in_workflow(self):
        """_run_memory_cycle should work with completed tasks."""
        orch = MultiAgentOrchestrator(use_reasonix=False)
        from orchestrator.orchestrator import Task
        tasks = [
            Task(id="T-WF-M1", agent="coder", description="Build feature X",
                 status="completed", cost=0.15),
            Task(id="T-WF-M2", agent="tester", description="Test feature X",
                 status="completed", cost=0.08),
        ]
        insights = orch._run_memory_cycle(tasks, {"total_cost_usd": 0.23})
        assert insights["gate_health"]["pass_rate"] >= 0.0
        assert insights["agent_efficiency"]["total_cost"] >= 0.0
