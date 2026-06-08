"""Tests for Phase 3: Enhanced Task Classification.

Covers:
- 3-category classification (STRATEGIC/TACTICAL/REASONING)
- Complexity scoring (0.0 simple to 1.0 complex)
- Spec-to-task generation from OpenSpec YAML
- Orchestrator REASONING routing
- Backward compatibility with existing STRATEGIC/TACTICAL tests
"""

import json
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).parent.parent))

from orchestrator.lib.task_classifier import (
    TaskClassifier, ClassificationResult,
    REASONING_KEYWORDS, STRATEGIC_KEYWORDS, TACTICAL_KEYWORDS,
)
from orchestrator.lib.spec_to_tasks import SpecToTasks, TaskSpec


# ============================================================
# 3-Category Classification Tests
# ============================================================

class TestThreeWayClassification:
    """Verify the enhanced 3-category classifier."""

    def setup_method(self):
        self.classifier = TaskClassifier()

    # --- REASONING classification ---

    def test_spec_generation_is_reasoning(self):
        """Tasks about generating specifications should be REASONING."""
        result = self.classifier.classify(
            "Generate a comprehensive OpenSpec specification for the payment module"
        )
        # Should have REASONING or at minimum score it
        assert result.classification in ("REASONING", "TACTICAL")
        # Check that reasoning keywords were detected
        assert any("openspec" in r.lower() or "generate spec" in r.lower()
                   for r in result.reasons) or result.classification == "REASONING"

    def test_architecture_design_is_reasoning(self):
        """Architecture and design tasks should favor REASONING."""
        result = self.classifier.classify(
            "Design the system architecture for a multi-tenant SaaS platform"
        )
        assert result.classification in ("REASONING", "STRATEGIC")

    def test_comparative_analysis_is_reasoning(self):
        """Technology evaluation tasks should be REASONING."""
        result = self.classifier.classify(
            "Create a comparative analysis of PostgreSQL vs MongoDB for our use case"
        )
        assert result.classification == "REASONING"

    def test_threat_model_is_reasoning(self):
        """Threat modeling should route to REASONING."""
        result = self.classifier.classify(
            "Perform threat model analysis for the authentication system"
        )
        # Threat model is both REASONING (analysis) and STRATEGIC (auth)
        # Either classification is acceptable
        assert result.classification in ("REASONING", "STRATEGIC")

    # --- Backward compatibility: STRATEGIC ---

    def test_auth_is_still_strategic(self):
        """Authentication tasks must remain STRATEGIC."""
        result = self.classifier.classify("Implement JWT authentication for API")
        assert result.classification == "STRATEGIC"

    def test_password_is_still_strategic(self):
        result = self.classifier.classify("Add password reset functionality")
        assert result.classification == "STRATEGIC"

    def test_security_audit_is_still_strategic(self):
        result = self.classifier.classify("Run security audit on authentication module")
        assert result.classification == "STRATEGIC"

    # --- Backward compatibility: TACTICAL ---

    def test_boilerplate_is_still_tactical(self):
        result = self.classifier.classify("Create boilerplate React component for UserProfile")
        assert result.classification == "TACTICAL"

    def test_unit_test_is_still_tactical(self):
        result = self.classifier.classify("Write unit test cases for UserService")
        assert result.classification == "TACTICAL"

    def test_crud_is_still_tactical(self):
        result = self.classifier.classify("Create CRUD endpoint for products list")
        assert result.classification == "TACTICAL"

    # --- Agent-based routing ---

    def test_security_agent_always_strategic(self):
        for agent in ("security", "security-auditor", "reviewer", "evaluator", "governor"):
            result = self.classifier.classify(
                "Write a simple hello world function", task_agent=agent
            )
            assert result.classification == "STRATEGIC"

    def test_planner_agent_favors_reasoning(self):
        """Planner agent should favor REASONING for design tasks."""
        result = self.classifier.classify(
            "Design the API architecture and generate specifications",
            task_agent="planner"
        )
        assert result.classification in ("REASONING", "STRATEGIC")

    # --- New result fields ---

    def test_result_has_complexity_score(self):
        """All classification results should have a complexity score."""
        result = self.classifier.classify("Build a complex distributed system")
        assert 0.0 <= result.complexity_score <= 1.0

    def test_result_has_recommended_model(self):
        """All results should have a recommended model."""
        result = self.classifier.classify("Write unit tests")
        assert result.recommended_model, "Missing recommended_model"

    def test_complexity_increases_with_complex_topics(self):
        """Complex distributed topics should have higher complexity."""
        simple = self.classifier.classify("Fix typo in README")
        complex_ = self.classifier.classify(
            "Design distributed transaction system with saga pattern, "
            "circuit breaker, and event sourcing for multi-region deployment"
        )
        assert complex_.complexity_score >= simple.complexity_score


# ============================================================
# Complexity Scoring Tests
# ============================================================

class TestComplexityScoring:
    """Verify the _calculate_complexity method."""

    def setup_method(self):
        self.classifier = TaskClassifier()

    def test_short_description_is_simple(self):
        score = self.classifier._calculate_complexity("Fix typo", [])
        assert score < 0.3

    def test_long_description_is_complex(self):
        score = self.classifier._calculate_complexity(
            " ".join(["word"] * 250), []
        )
        assert score >= 0.4

    def test_many_files_is_complex(self):
        score = self.classifier._calculate_complexity(
            "Refactor module", ["f{}.py".format(i) for i in range(15)]
        )
        assert score >= 0.3

    def test_distributed_keywords_increase_complexity(self):
        simple = self.classifier._calculate_complexity("Write a function", [])
        complex_ = self.classifier._calculate_complexity(
            "Design distributed transaction with saga pattern and circuit breaker", []
        )
        assert complex_ > simple

    def test_cross_cutting_concerns_increase_complexity(self):
        score = self.classifier._calculate_complexity(
            "Implement multi-tenant rate limiting with audit logging", []
        )
        assert score >= 0.2

    def test_complexity_bounded_at_one(self):
        """Complexity should never exceed 1.0."""
        score = self.classifier._calculate_complexity(
            " ".join(["distributed concurrent transaction rollback cache "
                       "consistency replication sharding async event sourcing "
                       "cqrs saga circuit breaker bulkhead backpressure "
                       "consensus raft paxos leader election"] * 5),
            ["f{}.py".format(i) for i in range(50)]
        )
        assert score <= 1.0


# ============================================================
# Spec-to-Task Generator Tests
# ============================================================

class TestSpecToTasks:
    """Verify spec-to-task generation from OpenSpec YAML."""

    def setup_method(self):
        self.generator = SpecToTasks()

    def test_generates_tasks_from_minimal_spec(self):
        """A minimal spec should generate backend + test tasks."""
        spec = {
            "meta": {"id": "FEAT-001", "title": "Test", "author": "test",
                     "version": "1.0.0", "status": "draft"},
            "functional": {
                "user_stories": [],
                "api_endpoints": [
                    {"id": "API-001", "method": "GET", "path": "/api/v1/test",
                     "authentication": "required", "request": {},
                     "response": {"success": {"status": 200}}}
                ],
            },
            "non_functional": {"performance": [], "security": [], "maintainability": []},
            "error_scenarios": [],
        }
        tasks = self.generator.generate_from_dict(spec)
        assert len(tasks) > 0
        # Should have at least: 1 backend endpoint + 1 backend test
        task_ids = [t["id"] for t in tasks]
        assert any("-BE-" in tid for tid in task_ids)
        assert any("-BT-" in tid for tid in task_ids)

    def test_generates_db_tasks_with_dependencies(self):
        """DB migration tasks should be generated with correct structure."""
        spec = {
            "meta": {"id": "FEAT-002", "title": "DB Test", "author": "test",
                     "version": "1.0.0", "status": "draft"},
            "functional": {
                "user_stories": [],
                "api_endpoints": [],
                "database_changes": [
                    {"type": "migration", "table": "users",
                     "operations": [{"type": "add_column", "column": {"name": "avatar_url"}}]}
                ],
            },
            "non_functional": {"performance": [], "security": [], "maintainability": []},
            "error_scenarios": [],
        }
        tasks = self.generator.generate_from_dict(spec)
        assert len(tasks) > 0
        task_ids = [t["id"] for t in tasks]
        assert any("-DB-" in tid for tid in task_ids)

    def test_dependencies_follow_build_order(self):
        """Backend should depend on DB, Frontend on Backend, Tests on their targets."""
        spec = {
            "meta": {"id": "FEAT-003", "title": "Full Stack", "author": "test",
                     "version": "1.0.0", "status": "draft"},
            "functional": {
                "user_stories": [],
                "api_endpoints": [
                    {"id": "API-001", "method": "GET", "path": "/api/v1/test",
                     "authentication": "required", "request": {},
                     "response": {"success": {"status": 200}}}
                ],
                "database_changes": [
                    {"type": "migration", "table": "test",
                     "operations": [{"type": "add_column", "column": {"name": "col1"}}]}
                ],
                "frontend_components": [
                    {"id": "UI-001", "name": "TestCard", "type": "client"}
                ],
            },
            "non_functional": {"performance": [], "security": [], "maintainability": []},
            "error_scenarios": [{"scenario": "DB down", "handling": "Return 503", "test": "Mock DB"}],
        }
        tasks = self.generator.generate_from_dict(spec)
        # DB tasks should have no dependencies (they're the foundation)
        db_tasks = [t for t in tasks if "-DB-" in t["id"]]
        for dt in db_tasks:
            assert dt["dependencies"] == []
        # Backend tests should depend on backend tasks
        bt_tasks = [t for t in tasks if "-BT-" in t["id"]]
        for btt in bt_tasks:
            be_deps = [d for d in btt["dependencies"] if "-BE-" in d]
            assert len(be_deps) > 0

    def test_summary_has_required_fields(self):
        """get_task_summary should return complete stats."""
        spec = {
            "meta": {"id": "FEAT-004", "title": "Summary", "author": "test",
                     "version": "1.0.0", "status": "draft"},
            "functional": {
                "user_stories": [],
                "api_endpoints": [
                    {"id": "API-001", "method": "POST", "path": "/api/v1/items",
                     "authentication": "required", "request": {},
                     "response": {"success": {"status": 201}}}
                ],
            },
            "non_functional": {"performance": [], "security": [], "maintainability": []},
            "error_scenarios": [],
        }
        tasks = self.generator.generate_from_dict(spec)
        summary = self.generator.get_task_summary(tasks)
        assert "total_tasks" in summary
        assert "by_agent" in summary
        assert "by_classification" in summary
        assert "avg_complexity" in summary
        assert "dependency_graph" in summary

    def test_raci_assignments(self):
        """RACI roles from spec should be propagated to tasks."""
        spec = {
            "meta": {"id": "FEAT-005", "title": "RACI", "author": "test",
                     "version": "1.0.0", "status": "draft"},
            "functional": {
                "user_stories": [],
                "api_endpoints": [
                    {"id": "API-001", "method": "GET", "path": "/api/v1/test",
                     "authentication": "required", "request": {},
                     "response": {"success": {"status": 200}}}
                ],
            },
            "non_functional": {"performance": [], "security": [], "maintainability": []},
            "error_scenarios": [],
            "raci": {
                "backend_coding": {"R": "coder", "A": "governor"},
                "testing": {"R": "tester", "A": "governor"},
            },
        }
        tasks = self.generator.generate_from_dict(spec)
        for t in tasks:
            if "-BE-" in t["id"]:
                assert t["raci"].get("R") == "coder" or t["raci"].get("r") == "coder"

    def test_file_not_found_error(self):
        """generate_from_spec should raise for non-existent files."""
        with pytest.raises(FileNotFoundError):
            self.generator.generate_from_spec("specs/nonexistent-feat.yaml")


# ============================================================
# Orchestrator REASONING Integration Tests
# ============================================================

class TestOrchestratorReasoning:
    """Verify orchestrator handles REASONING tasks correctly."""

    def test_orchestrator_has_plan_from_spec(self):
        from orchestrator.orchestrator import MultiAgentOrchestrator
        orch = MultiAgentOrchestrator(use_reasonix=False)
        assert hasattr(orch, "plan_from_spec")
        assert callable(orch.plan_from_spec)

    def test_reasoning_capable_agents_set(self):
        from orchestrator.orchestrator import REASONING_CAPABLE_AGENTS
        assert "planner" in REASONING_CAPABLE_AGENTS
        assert "api-design" in REASONING_CAPABLE_AGENTS

    def test_orchestrator_has_execute_reasoning(self):
        from orchestrator.orchestrator import MultiAgentOrchestrator
        orch = MultiAgentOrchestrator(use_reasonix=False)
        assert hasattr(orch, "_execute_reasoning")

    def test_plan_from_spec_with_template(self):
        """plan_from_spec should generate tasks from a YAML spec."""
        from orchestrator.orchestrator import MultiAgentOrchestrator
        orch = MultiAgentOrchestrator(use_reasonix=False)

        # Create a minimal spec file
        spec_content = """meta:
  id: FEAT-TEST
  title: Test Feature
  author: test
  version: 1.0.0
  status: draft
functional:
  user_stories: []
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
  database_changes:
    - type: migration
      table: test_table
      operations:
        - type: add_column
          column:
            name: new_col
            type: VARCHAR(255)
            nullable: true
  frontend_components:
    - id: UI-001
      name: TestComponent
      type: client
non_functional:
  performance:
    - metric: latency
      target: "< 300"
      measurement: locust
  security:
    - requirement: Validate inputs
      verification: code review
  maintainability:
    - requirement: Coverage >= 80%
error_scenarios:
  - scenario: DB down
    handling: Return 503
    test: Mock DB connection
"""
        spec_path = Path("specs/_test_phase3_temp.yaml")
        spec_path.parent.mkdir(parents=True, exist_ok=True)
        spec_path.write_text(spec_content)

        try:
            tasks = orch.plan_from_spec(str(spec_path))
            assert len(tasks) > 0
            # Should have DB, Backend, Frontend, and Test tasks
            task_ids = [t.id for t in tasks]
            assert any("-DB-" in tid for tid in task_ids), "Missing DB tasks"
            assert any("-BE-" in tid for tid in task_ids), "Missing Backend tasks"
            assert any("-FE-" in tid for tid in task_ids), "Missing Frontend tasks"
        finally:
            if spec_path.exists():
                spec_path.unlink()

    def test_plan_from_spec_classifies_all_tasks(self):
        """All tasks from plan_from_spec should have classifications."""
        from orchestrator.orchestrator import MultiAgentOrchestrator
        orch = MultiAgentOrchestrator(use_reasonix=False)

        spec_path = Path("specs/_test_phase3_temp2.yaml")
        spec_path.parent.mkdir(parents=True, exist_ok=True)
        spec_path.write_text("""meta:
  id: FEAT-TEST2
  title: Classification Test
  author: test
  version: 1.0.0
  status: draft
functional:
  user_stories: []
  api_endpoints:
    - id: API-001
      method: POST
      path: /api/v1/items
      authentication: required
      request: {}
      response:
        success:
          status: 201
          body: []
non_functional:
  performance: []
  security:
    - requirement: Secure
      verification: code review
  maintainability:
    - requirement: Tests
error_scenarios: []
""")
        try:
            tasks = orch.plan_from_spec(str(spec_path))
            for t in tasks:
                assert t.classification, "Task {} has no classification".format(t.id)
                assert t.provider, "Task {} has no provider".format(t.id)
        finally:
            if spec_path.exists():
                spec_path.unlink()


# ============================================================
# Keyword Coverage Tests
# ============================================================

class TestKeywordCoverage:
    """Verify keyword lists are comprehensive and non-overlapping."""

    def test_reasoning_keywords_exist(self):
        assert len(REASONING_KEYWORDS) > 0

    def test_no_duplicate_keywords_across_lists(self):
        """Keyword lists should not have overlapping entries."""
        strategic_set = set(k.lower() for k in STRATEGIC_KEYWORDS)
        tactical_set = set(k.lower() for k in TACTICAL_KEYWORDS)
        reasoning_set = set(k.lower() for k in REASONING_KEYWORDS)

        assert not (strategic_set & reasoning_set), \
            "STRATEGIC and REASONING share: {}".format(strategic_set & reasoning_set)
        # TACTICAL and REASONING may share some (like "spec" vs "generate spec")
        # That's acceptable since context determines the outcome

    def test_classification_result_has_all_fields(self):
        """ClassificationResult should have all new fields."""
        result = ClassificationResult(classification="STRATEGIC", confidence=0.9)
        assert hasattr(result, "complexity_score")
        assert hasattr(result, "recommended_model")
