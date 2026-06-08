"""Tests for Phase 1 Foundation: OpenSpec validator, memory, CLI config.

Validates the new infrastructure added in the Phase 1 hardening:
- OpenSpec schema validation (valid/invalid specs, templates, edge cases)
- Sub-Agent CLI configuration (defaults, model routing, env resolution)
- Memory file integrity (all JSON files valid and complete)
- CLI commands (help, spec, code, gate, task, review stubs)
"""

import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from orchestrator.lib.openspec_validator import (
    OpenSpecValidator, ValidationResult, ValidationIssue,
    REQUIRED_SECTIONS, REQUIRED_META_FIELDS, VALID_STATUSES,
)


# ============================================================
# OpenSpec Validator Tests
# ============================================================

class TestOpenSpecValidator:
    """Verify OpenSpec YAML validation logic."""

    def setup_method(self):
        self.validator = OpenSpecValidator()

    # --- Valid Spec ---

    def test_valid_minimal_spec_passes(self):
        """A complete minimal spec should pass validation."""
        from orchestrator.lib.openspec_validator import OpenSpecValidator
        spec = {
            "meta": {
                "id": "FEAT-001",
                "title": "Test Feature",
                "author": "test",
                "version": "1.0.0",
                "status": "draft",
            },
            "functional": {
                "user_stories": [
                    {
                        "id": "US-001",
                        "role": "user",
                        "action": "do something",
                        "benefit": "get value",
                        "acceptance_criteria": ["Given X, when Y, then Z"],
                    }
                ],
                "api_endpoints": [
                    {
                        "id": "API-001",
                        "method": "GET",
                        "path": "/api/v1/test",
                        "authentication": "required",
                        "request": {},
                        "response": {
                            "success": {"status": 200, "body": []},
                            "errors": [
                                {"status": 401, "code": "UNAUTHORIZED", "description": "No auth"},
                            ],
                        },
                    }
                ],
            },
            "non_functional": {
                "performance": [
                    {"metric": "p95_latency", "target": "< 300", "measurement": "pytest"},
                ],
                "security": [
                    {"requirement": "Validate inputs", "verification": "code review"},
                ],
                "maintainability": [
                    {"requirement": "Coverage >= 80%"},
                ],
            },
            "error_scenarios": [
                {
                    "scenario": "DB down",
                    "handling": "Return 503",
                    "test": "Mock DB connection error",
                },
            ],
        }
        result = OpenSpecValidator.validate_dict(spec)
        assert result.is_valid, f"Expected valid, got {result.error_count} errors: {[i.message for i in result.issues]}"

    # --- Missing Sections ---

    def test_missing_meta_section_is_error(self):
        result = OpenSpecValidator.validate_dict({"functional": {}, "non_functional": {}, "error_scenarios": []})
        assert not result.is_valid
        assert any("meta" in i.section for i in result.issues)

    def test_missing_functional_section_is_error(self):
        result = OpenSpecValidator.validate_dict({"meta": {"id": "X", "title": "X", "author": "X", "version": "1.0.0", "status": "draft"}, "non_functional": {}, "error_scenarios": []})
        assert not result.is_valid

    def test_missing_non_functional_section_is_error(self):
        result = OpenSpecValidator.validate_dict({"meta": {"id": "X", "title": "X", "author": "X", "version": "1.0.0", "status": "draft"}, "functional": {"user_stories": [], "api_endpoints": []}, "error_scenarios": []})
        assert not result.is_valid

    def test_missing_error_scenarios_section_is_error(self):
        result = OpenSpecValidator.validate_dict({"meta": {"id": "X", "title": "X", "author": "X", "version": "1.0.0", "status": "draft"}, "functional": {"user_stories": [], "api_endpoints": []}, "non_functional": {"performance": [], "security": [], "maintainability": []}})
        assert not result.is_valid

    # --- Meta Validation ---

    def test_missing_meta_id_is_error(self):
        spec = {
            "meta": {"title": "No ID", "author": "test", "version": "1.0.0", "status": "draft"},
            "functional": {"user_stories": [], "api_endpoints": []},
            "non_functional": {"performance": [], "security": [], "maintainability": []},
            "error_scenarios": [],
        }
        result = OpenSpecValidator.validate_dict(spec)
        assert not result.is_valid
        assert any("id" in i.field for i in result.issues)

    def test_invalid_status_is_error(self):
        spec = {
            "meta": {"id": "X", "title": "X", "author": "X", "version": "1.0.0", "status": "invalid-status"},
            "functional": {"user_stories": [], "api_endpoints": []},
            "non_functional": {"performance": [], "security": [], "maintainability": []},
            "error_scenarios": [],
        }
        result = OpenSpecValidator.validate_dict(spec)
        assert not result.is_valid
        assert any("status" in i.field for i in result.issues)

    def test_non_semver_version_is_warning(self):
        spec = {
            "meta": {"id": "X", "title": "X", "author": "X", "version": "v1", "status": "draft"},
            "functional": {"user_stories": [], "api_endpoints": []},
            "non_functional": {"performance": [], "security": [], "maintainability": []},
            "error_scenarios": [],
        }
        result = OpenSpecValidator.validate_dict(spec)
        assert any("version" in w.field for w in result.warnings)

    # --- API Endpoint Validation ---

    def test_endpoint_missing_method_is_error(self):
        spec = self._minimal_spec()
        spec["functional"]["api_endpoints"] = [{
            "id": "API-001", "path": "/test", "authentication": "required",
            "request": {}, "response": {"success": {"status": 200}},
        }]
        result = OpenSpecValidator.validate_dict(spec)
        assert not result.is_valid
        assert any("method" in i.field for i in result.issues)

    def test_invalid_http_method_is_error(self):
        spec = self._minimal_spec()
        spec["functional"]["api_endpoints"] = [{
            "id": "API-001", "method": "INVALID", "path": "/test",
            "authentication": "required", "request": {},
            "response": {"success": {"status": 200}},
        }]
        result = OpenSpecValidator.validate_dict(spec)
        assert not result.is_valid

    def test_endpoint_missing_response_success_is_error(self):
        spec = self._minimal_spec()
        spec["functional"]["api_endpoints"] = [{
            "id": "API-001", "method": "GET", "path": "/test",
            "authentication": "required", "request": {},
            "response": {},
        }]
        result = OpenSpecValidator.validate_dict(spec)
        assert not result.is_valid
        assert any("success" in i.message.lower() for i in result.issues)

    # --- NFR Validation ---

    def test_nfr_missing_security_is_error(self):
        spec = self._minimal_spec()
        spec["non_functional"] = {
            "performance": [{"metric": "latency", "target": "< 100", "measurement": "locust"}],
            "maintainability": [{"requirement": "Coverage >= 80%"}],
        }
        result = OpenSpecValidator.validate_dict(spec)
        assert not result.is_valid
        assert any("security" in i.field for i in result.issues)

    def test_performance_target_without_operator_is_error(self):
        spec = self._minimal_spec()
        spec["non_functional"]["performance"] = [
            {"metric": "latency", "target": "300", "measurement": "locust"},
        ]
        result = OpenSpecValidator.validate_dict(spec)
        assert not result.is_valid
        assert any("measurable" in i.message.lower() for i in result.issues)

    def test_performance_target_with_less_than_is_valid(self):
        spec = self._minimal_spec()
        spec["non_functional"]["performance"] = [
            {"metric": "latency", "target": "< 300", "measurement": "locust"},
        ]
        result = OpenSpecValidator.validate_dict(spec)
        # Should be valid for performance (may have other warnings)
        perf_errors = [i for i in result.issues if "performance" in i.field]
        assert len(perf_errors) == 0

    def test_security_requirement_without_verification_is_error(self):
        spec = self._minimal_spec()
        spec["non_functional"]["security"] = [
            {"requirement": "Something secure"},
        ]
        result = OpenSpecValidator.validate_dict(spec)
        assert any("verification" in i.message.lower() for i in result.issues)

    # --- Error Scenario Validation ---

    def test_error_scenario_without_test_is_error(self):
        spec = self._minimal_spec()
        spec["error_scenarios"] = [
            {"scenario": "DB failure", "handling": "Return 503"},
        ]
        result = OpenSpecValidator.validate_dict(spec)
        assert any("test" in i.field for i in result.issues)

    def test_error_scenario_not_a_list_is_error(self):
        spec = self._minimal_spec()
        spec["error_scenarios"] = "not a list"
        result = OpenSpecValidator.validate_dict(spec)
        assert not result.is_valid
        assert any("list" in i.message.lower() for i in result.issues)

    # --- RACI Validation ---

    def test_raci_multiple_accountable_is_error(self):
        spec = self._minimal_spec()
        spec["raci"] = {
            "coding": {"R": "coder", "A": ["person1", "person2"]},
        }
        result = OpenSpecValidator.validate_dict(spec)
        assert any("Accountable" in i.message for i in result.issues)

    def test_raci_missing_accountable_is_error(self):
        spec = self._minimal_spec()
        spec["raci"] = {
            "coding": {"R": "coder"},
        }
        result = OpenSpecValidator.validate_dict(spec)
        assert any("Accountable" in i.message for i in result.issues)

    # --- File Validation ---

    def test_nonexistent_file_is_error(self):
        result = self.validator.validate("specs/nonexistent-file.yaml")
        assert not result.is_valid
        assert any("not found" in i.message.lower() for i in result.issues)

    def test_template_files_exist(self):
        """All 4 template files should exist."""
        templates_dir = Path("specs/templates")
        assert templates_dir.is_dir()
        for name in ["api-endpoint.yaml", "db-schema.yaml", "react-component.yaml", "nextjs-page.yaml"]:
            assert (templates_dir / name).exists(), f"Missing template: {name}"

    # --- Convenience Methods ---

    def test_quick_check_returns_tuple(self):
        ok, summary = self.validator.quick_check("specs/templates/api-endpoint.yaml")
        assert isinstance(ok, bool)
        assert isinstance(summary, str)

    def test_validate_dict_with_empty_dict_has_errors(self):
        result = OpenSpecValidator.validate_dict({})
        assert not result.is_valid
        assert result.error_count >= 4  # Missing all 4 required sections

    # --- Helper ---

    @staticmethod
    def _minimal_spec():
        """Build a minimal spec dict that passes all basic structure checks."""
        return {
            "meta": {"id": "X", "title": "X", "author": "X", "version": "1.0.0", "status": "draft"},
            "functional": {
                "user_stories": [],
                "api_endpoints": [],
            },
            "non_functional": {
                "performance": [{"metric": "latency", "target": "< 100", "measurement": "locust"}],
                "security": [{"requirement": "Secure", "verification": "code review"}],
                "maintainability": [{"requirement": "Coverage >= 80%"}],
            },
            "error_scenarios": [
                {"scenario": "X", "handling": "Y", "test": "Z"},
            ],
        }


# ============================================================
# Memory Infrastructure Tests
# ============================================================

class TestMemoryInfrastructure:
    """Verify memory JSON files exist and have correct structure."""

    def test_project_context_exists(self):
        path = Path(".claude/memory/project-context.json")
        assert path.exists(), "project-context.json missing"
        data = json.loads(path.read_text())
        assert "project" in data
        assert "architecture" in data
        assert "nfr" in data
        assert "patterns" in data

    def test_project_context_has_cost_limits(self):
        path = Path(".claude/memory/project-context.json")
        data = json.loads(path.read_text())
        cost_caps = data["nfr"]["cost"]["cost_caps_by_agent"]
        assert "planner" in cost_caps
        assert "reviewer" in cost_caps
        assert "coder" in cost_caps

    def test_gate_history_exists(self):
        path = Path(".claude/memory/gate-history.json")
        assert path.exists(), "gate-history.json missing"
        data = json.loads(path.read_text())
        assert "patterns" in data
        assert "execution_log" in data
        assert "thresholds" in data

    def test_gate_history_has_auto_improve_threshold(self):
        path = Path(".claude/memory/gate-history.json")
        data = json.loads(path.read_text())
        assert data["thresholds"]["auto_improve_trigger_count"] == 3

    def test_agent_performance_exists(self):
        path = Path(".claude/memory/agent-performance.json")
        assert path.exists(), "agent-performance.json missing"
        data = json.loads(path.read_text())
        agents = data["agents"]
        assert "governor" in agents
        assert "coder" in agents
        assert "reasonix-executor" in agents

    def test_agent_performance_tracks_hybrid_agents(self):
        path = Path(".claude/memory/agent-performance.json")
        data = json.loads(path.read_text())
        assert data["agents"]["coder"]["hybrid"] is True
        assert data["agents"]["tester"]["hybrid"] is True
        assert data["agents"]["reasonix-executor"]["model"] == "deepseek-v4-flash"

    def test_cost_tracking_exists(self):
        path = Path(".claude/memory/cost-tracking.json")
        assert path.exists(), "cost-tracking.json missing"
        data = json.loads(path.read_text())
        assert "session_totals" in data
        assert "by_model" in data
        assert "by_task" in data

    def test_cost_tracking_has_budget(self):
        path = Path(".claude/memory/cost-tracking.json")
        data = json.loads(path.read_text())
        assert data["budget"]["session_limit_usd"] == 25.00

    def test_all_memory_files_are_valid_json(self):
        """Every .json file in .claude/memory/ should be valid JSON."""
        memory_dir = Path(".claude/memory")
        for f in memory_dir.glob("*.json"):
            try:
                json.loads(f.read_text())
            except json.JSONDecodeError as e:
                pytest.fail("Invalid JSON in {}: {}".format(f.name, e))


# ============================================================
# Sub-Agent CLI Config Tests
# ============================================================

class TestSubAgentConfig:
    """Verify Sub-Agent CLI configuration loading."""

    def test_config_loads_with_defaults(self):
        from tools.subagent.core.config import SubAgentConfig
        config = SubAgentConfig()
        all_cfg = config.get_all()
        assert "models" in all_cfg
        assert "routing" in all_cfg

    def test_config_has_three_model_types(self):
        from tools.subagent.core.config import SubAgentConfig
        config = SubAgentConfig()
        for model_type in ("reasoning", "coding", "review"):
            model = config.get_model(model_type)
            assert model, "Missing model type: {}".format(model_type)
            assert "provider" in model
            assert "model" in model

    def test_config_routing_defaults(self):
        from tools.subagent.core.config import SubAgentConfig
        config = SubAgentConfig()
        assert config.get_route("backend_code") == "coding"
        assert config.get_route("spec_generation") == "reasoning"
        assert config.get_route("unknown_type") == "coding"  # default

    def test_config_model_config_typed(self):
        from tools.subagent.core.config import SubAgentConfig
        config = SubAgentConfig()
        mc = config.get_model_config("coding")
        assert mc is not None
        assert mc.provider == "deepseek"
        assert mc.max_tokens == 8000

    def test_config_api_key_from_env(self):
        from tools.subagent.core.config import SubAgentConfig
        config = SubAgentConfig()
        # Without env var set, should be None
        key = config.get_api_key("coding")
        assert key is None

    def test_config_api_key_from_env_var(self, monkeypatch):
        from tools.subagent.core.config import SubAgentConfig
        monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key-123")
        config = SubAgentConfig()
        key = config.get_api_key("coding")
        assert key == "test-key-123"

    def test_config_path_properties(self):
        from tools.subagent.core.config import SubAgentConfig
        config = SubAgentConfig()
        assert config.specs_dir == "specs"
        assert config.gate_dir == ".claude/gates"
        assert config.memory_dir == ".claude/memory"

    def test_config_get_all_returns_copy(self):
        from tools.subagent.core.config import SubAgentConfig
        config = SubAgentConfig()
        cfg = config.get_all()
        cfg["modified"] = True
        # Original should not be affected
        assert "modified" not in config.get_all()

    def test_config_model_not_found_returns_empty(self):
        from tools.subagent.core.config import SubAgentConfig
        config = SubAgentConfig()
        model = config.get_model("nonexistent")
        assert model == {}

    def test_config_model_config_not_found_returns_none(self):
        from tools.subagent.core.config import SubAgentConfig
        config = SubAgentConfig()
        mc = config.get_model_config("nonexistent")
        assert mc is None


# ============================================================
# Sub-Agent CLI Entry Point Tests
# ============================================================

class TestSubAgentCLI:
    """Verify Sub-Agent CLI command behavior."""

    def test_cli_no_command_shows_help(self):
        from tools.subagent.subagent import main
        exit_code = main([])
        assert exit_code == 0  # Help prints, no error

    def test_cli_spec_missing_file(self):
        from tools.subagent.subagent import main
        exit_code = main(["spec", "nonexistent-file.md"])
        assert exit_code == 1

    def test_cli_gate_runs_without_error(self):
        from tools.subagent.subagent import main
        exit_code = main(["gate", "all"])
        assert exit_code == 0

    def test_cli_task_create(self):
        from tools.subagent.subagent import main
        exit_code = main(["task", "create", "--id", "FEAT-001", "--title", "Test"])
        assert exit_code == 0

    def test_cli_review_missing_file(self):
        from tools.subagent.subagent import main
        exit_code = main(["review", "nonexistent.py"])
        assert exit_code == 1

    def test_cli_config_outputs_json(self):
        from tools.subagent.subagent import main
        exit_code = main(["config"])
        assert exit_code == 0

    def test_cli_code_invalid_target(self):
        from tools.subagent.subagent import main
        # Write a minimal spec file first
        spec_path = Path("specs/_test_cli_temp.yaml")
        spec_path.parent.mkdir(parents=True, exist_ok=True)
        spec_path.write_text("meta:\n  id: TEST\n  title: Test\n  author: test\n  version: 1.0.0\n  status: draft\nfunctional:\n  user_stories: []\n  api_endpoints: []\nnon_functional:\n  performance: []\n  security: []\n  maintainability: []\nerror_scenarios: []\n")
        try:
            # argparse exits with SystemExit(2) for invalid choices
            with pytest.raises(SystemExit):
                main(["code", str(spec_path), "invalid_target"])
        finally:
            if spec_path.exists():
                spec_path.unlink()


# ============================================================
# Template Content Tests
# ============================================================

class TestTemplates:
    """Verify OpenSpec templates have correct structure."""

    def test_api_endpoint_template_has_all_sections(self):
        import yaml
        with open("specs/templates/api-endpoint.yaml", "r") as f:
            spec = yaml.safe_load(f)
        for section in REQUIRED_SECTIONS:
            assert section in spec, "Missing section: {}".format(section)

    def test_db_schema_template_has_reversibility(self):
        import yaml
        with open("specs/templates/db-schema.yaml", "r") as f:
            spec = yaml.safe_load(f)
        db_changes = spec.get("functional", {}).get("database_changes", [])
        assert len(db_changes) > 0
        assert "reversibility" in db_changes[0]

    def test_react_component_template_has_accessibility(self):
        import yaml
        with open("specs/templates/react-component.yaml", "r") as f:
            spec = yaml.safe_load(f)
        components = spec.get("functional", {}).get("frontend_components", [])
        assert len(components) > 0
        assert "accessibility" in components[0]

    def test_nextjs_page_template_has_metadata(self):
        import yaml
        with open("specs/templates/nextjs-page.yaml", "r") as f:
            spec = yaml.safe_load(f)
        page = spec.get("functional", {}).get("page", {})
        assert "metadata" in page
        assert "route" in page
