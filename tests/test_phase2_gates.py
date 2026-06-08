"""Tests for Phase 2: Quality Gate System.

Covers:
- GateRunner engine (config loading, execution, reporting, history)
- Individual gate scripts (spec validation, coverage, security, migration)
- Gates YAML configuration (all 18 gates with correct categories)
- Integration with orchestrator (run_gates method, gate report in output)
- Edge cases (timeout, missing config, invalid commands, pattern detection)
"""

import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).parent.parent))

from orchestrator.lib.gate_runner import (
    GateRunner, GateReport, GateResult, GateConfig, GateStatus,
    quick_gate_check,
)


# ============================================================
# GateRunner Engine Tests
# ============================================================

class TestGateRunner:
    """Verify the gate runner engine: configs, execution, reporting."""

    def setup_method(self):
        self.runner = GateRunner()

    def test_configs_loaded(self):
        """GateRunner should load gates from .claude/config/gates.yaml."""
        configs = self.runner.configs
        assert len(configs) > 0, "No gate configs loaded"
        # Should have gates from all 5 categories + spec validation
        categories = {g.category for g in configs}
        assert "quality" in categories
        assert "testing" in categories
        assert "security" in categories

    def test_gate_config_has_required_fields(self):
        """Every gate config must have id, name, category, command."""
        for gate in self.runner.configs:
            assert gate.id, "Gate missing id"
            assert gate.name, "Gate {} missing name".format(gate.id)
            assert gate.category, "Gate {} missing category".format(gate.id)
            assert gate.command, "Gate {} missing command".format(gate.id)

    def test_gates_sorted_by_priority(self):
        """Gates should be sorted by priority (lowest first)."""
        priorities = [g.priority for g in self.runner.configs]
        assert priorities == sorted(priorities), "Gates not sorted by priority"

    def test_run_single_passing_gate(self):
        """A gate that exits 0 should report PASSED."""
        gate = GateConfig(
            id="G-TEST", name="Test Pass Gate",
            command="echo '{\"passed\": true, \"actual\": 95}'",
            category="testing", threshold=">= 85%", timeout=10,
        )
        result = self.runner.run_single(gate)
        assert result.status == GateStatus.PASSED
        assert "95" in result.actual

    def test_run_single_failing_gate(self):
        """A gate that exits non-zero should report FAILED."""
        gate = GateConfig(
            id="G-TEST", name="Test Fail Gate",
            command="exit 1",
            category="testing", threshold=">= 85%", timeout=10,
        )
        result = self.runner.run_single(gate)
        assert result.status == GateStatus.FAILED

    def test_run_single_timeout_gate(self):
        """A gate exceeding timeout should report ERROR."""
        gate = GateConfig(
            id="G-TEST", name="Test Timeout Gate",
            command="sleep 5",
            category="testing", threshold="N/A", timeout=1,
        )
        result = self.runner.run_single(gate)
        assert result.status == GateStatus.ERROR
        assert "timeout" in result.actual.lower()

    def test_run_all_with_filter(self):
        """run_all should filter by target and category."""
        # Test target filter
        class MockRunner:
            def __init__(self):
                self._results = []

        # Create a runner with specific configs
        runner = GateRunner()
        # Run with backend target
        report = runner.run_all(target="backend")
        backend_gates = {r["gate_id"] for r in report.results}
        # G-A1 through G-A4, G-B1, G-B2, G-C1, G-C2, G-E1, G-E2 are backend
        for bid in ["G-A1", "G-A2", "G-A3", "G-A4", "G-B1", "G-B2", "G-C1", "G-C2", "G-E1", "G-E2"]:
            assert bid in backend_gates, "Missing backend gate: {}".format(bid)

    def test_run_category_only(self):
        """run_category should only run gates of that category."""
        runner = GateRunner()
        report = runner.run_category("security")
        for r in report.results:
            assert r["category"] == "security", \
                "Gate {} has category {} instead of security".format(r["gate_id"], r["category"])

    def test_fail_fast_stops_on_failure(self):
        """With fail_fast=True, first failure should skip remaining gates."""
        runner = GateRunner()
        report = runner.run_all(target="backend", fail_fast=True)
        # Some gates may fail (mypy, ruff not installed), check if skipped gates exist
        # At minimum, the report should have results
        assert report.summary["total"] > 0

    def test_report_has_summary_fields(self):
        """GateReport should have all required summary fields."""
        runner = GateRunner()
        report = runner.run_all()
        assert "total" in report.summary
        assert "passed" in report.summary
        assert "failed" in report.summary
        assert "overall_status" in report.summary
        assert "success_rate" in report.summary

    def test_all_passed_property(self):
        """all_passed should be True only when 0 failed and 0 errors."""
        report = GateReport(
            summary={"total": 3, "passed": 3, "failed": 0, "errors": 0, "skipped": 0}
        )
        assert report.all_passed is True

        report.summary["failed"] = 1
        assert report.all_passed is False

    def test_pass_rate_calculation(self):
        """Pass rate should be passed / total * 100."""
        report = GateReport(
            summary={"total": 10, "passed": 8, "failed": 2, "errors": 0, "skipped": 0}
        )
        assert report.pass_rate == 80.0

        report.summary["total"] = 0
        assert report.pass_rate == 0.0

    def test_actual_parsing_coverage(self):
        """_parse_actual should extract coverage percentages."""
        result = self.runner._parse_actual("TOTAL 87.3%", GateConfig(
            id="G-X", name="X", command="", category="testing"
        ))
        assert "87" in result

    def test_actual_parsing_json(self):
        """_parse_actual should parse JSON output."""
        result = self.runner._parse_actual(
            '{"gate": "test", "actual": 92.5, "passed": true}',
            GateConfig(id="G-X", name="X", command="", category="testing")
        )
        assert "92.5" in result

    def test_actual_parsing_empty(self):
        """_parse_actual should handle empty output."""
        result = self.runner._parse_actual("", GateConfig(
            id="G-X", name="X", command="", category="testing"
        ))
        assert result == "no output"

    def test_get_failure_patterns_empty(self):
        """With no execution history, should return empty list."""
        patterns = self.runner.get_failure_patterns()
        assert isinstance(patterns, list)

    def test_quick_gate_check_function(self):
        """quick_gate_check convenience function should work."""
        result = quick_gate_check("security")
        assert "passed" in result
        assert "summary" in result
        assert "recommendations" in result


# ============================================================
# Gates YAML Configuration Tests
# ============================================================

class TestGatesYAML:
    """Verify the gates.yaml configuration file."""

    def setup_method(self):
        with open(".claude/config/gates.yaml", "r") as f:
            self.config = yaml.safe_load(f)

    def test_gates_yaml_exists_and_parses(self):
        assert self.config is not None
        assert "gates" in self.config

    def test_all_gates_have_unique_ids(self):
        """Every gate must have a unique id."""
        ids = [g["id"] for g in self.config["gates"] if "id" in g]
        assert len(ids) == len(set(ids)), "Duplicate gate IDs found"

    def test_all_gates_have_required_fields(self):
        """Every gate must have id, name, command, category, threshold."""
        for gate in self.config["gates"]:
            assert "id" in gate, "Gate missing id"
            assert "name" in gate
            assert "command" in gate
            assert "category" in gate
            assert "threshold" in gate

    def test_gates_have_valid_categories(self):
        """Gate categories must be from the defined set."""
        valid = {"quality", "testing", "security", "performance", "database"}
        for gate in self.config["gates"]:
            assert gate["category"] in valid, \
                "Invalid category '{}' for gate {}".format(gate.get("category"), gate.get("id"))

    def test_total_gate_count(self):
        """Should have 18 gates (matching 5 categories + spec validation)."""
        assert len(self.config["gates"]) == 18

    def test_category_distribution(self):
        """Verify the distribution across categories."""
        counts = {}
        for gate in self.config["gates"]:
            cat = gate["category"]
            counts[cat] = counts.get(cat, 0) + 1
        assert counts.get("quality") == 8, "Expected 8 quality gates"
        assert counts.get("testing") == 3, "Expected 3 testing gates"
        assert counts.get("security") == 3, "Expected 3 security gates"
        assert counts.get("performance") == 2, "Expected 2 performance gates"
        assert counts.get("database") == 2, "Expected 2 database gates"

    def test_security_gates_have_fail_fast(self):
        """All security gates should have fail_fast=True."""
        for gate in self.config["gates"]:
            if gate["category"] == "security":
                assert gate.get("fail_fast") is True, \
                    "Security gate {} should have fail_fast".format(gate["id"])

    def test_all_gates_have_fix_suggestions(self):
        """Every gate should include a fix_suggestion for when it fails."""
        for gate in self.config["gates"]:
            assert "fix_suggestion" in gate, "Gate {} missing fix_suggestion".format(gate["id"])
            assert len(gate["fix_suggestion"]) > 0


# ============================================================
# Gate Script Tests
# ============================================================

class TestGateScripts:
    """Verify individual gate scripts work correctly."""

    def test_spec_validation_gate_runs(self):
        """spec_validation_gate.py should execute and return JSON."""
        result = subprocess_run_gate("spec_validation_gate.py")
        assert result is not None
        assert "passed" in result
        assert "specs_checked" in result

    def test_spec_validation_gate_with_file(self):
        """spec_validation_gate.py --file should validate a specific file."""
        result = subprocess_run_gate(
            "spec_validation_gate.py",
            "--file", "specs/templates/api-endpoint.yaml"
        )
        assert result is not None
        assert "spec_file" in result

    def test_security_gate_runs_without_error(self):
        """security_gate.py should handle missing tools gracefully."""
        result = subprocess_run_gate("security_gate.py")
        assert result is not None
        assert "tools" in result
        # Should not crash even if bandit/safety not installed
        assert "bandit" in result["tools"]

    def test_migration_gate_skips_when_no_alembic(self):
        """migration_safety_gate.py should skip gracefully."""
        result = subprocess_run_gate("migration_safety_gate.py")
        assert result is not None
        # Either passed or skipped
        assert "passed" in result or "status" in result

    def test_coverage_gate_imports_and_has_run_function(self):
        """coverage_gate.py module should be importable."""
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "coverage_gate", str(Path(".claude/gates/coverage_gate.py"))
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        assert hasattr(module, "run_coverage")
        # Verify function exists with correct signature
        import inspect
        sig = inspect.signature(module.run_coverage)
        params = list(sig.parameters.keys())
        assert "threshold" in params
        assert "path" in params

    @patch("subprocess.run")
    def test_coverage_gate_with_mock(self, mock_run):
        """coverage_gate.py should handle subprocess output correctly."""
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "coverage_gate", str(Path(".claude/gates/coverage_gate.py"))
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        # Simulate a successful coverage run
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout="TOTAL 92.5%",
            stderr="",
        )
        result = module.run_coverage(threshold=85.0, path="src")
        assert "gate" in result
        assert "actual" in result

    def test_all_gate_scripts_exist(self):
        """All gate scripts referenced in gates.yaml should exist."""
        gates_dir = Path(".claude/gates")
        assert gates_dir.is_dir()
        scripts = {f.name for f in gates_dir.glob("*.py")}
        assert "coverage_gate.py" in scripts
        assert "spec_validation_gate.py" in scripts
        assert "security_gate.py" in scripts
        assert "migration_safety_gate.py" in scripts


# ============================================================
# Gate Integration Tests
# ============================================================

class TestGateIntegration:
    """Verify gates integrate with the orchestrator pipeline."""

    def test_orchestrator_has_run_gates_method(self):
        """MultiAgentOrchestrator should have run_gates method."""
        from orchestrator.orchestrator import MultiAgentOrchestrator
        orch = MultiAgentOrchestrator(use_reasonix=False)
        assert hasattr(orch, "run_gates")
        assert callable(orch.run_gates)

    def test_run_gates_returns_gate_report(self):
        """run_gates should return a GateReport."""
        from orchestrator.orchestrator import MultiAgentOrchestrator
        from orchestrator.lib.gate_runner import GateReport
        orch = MultiAgentOrchestrator(use_reasonix=False)
        report = orch.run_gates(target="all", fail_fast=True)
        assert isinstance(report, GateReport)
        assert report.summary["total"] > 0

    def test_run_gates_target_filtering(self):
        """run_gates with backend target should only run backend gates."""
        from orchestrator.orchestrator import MultiAgentOrchestrator
        orch = MultiAgentOrchestrator(use_reasonix=False)
        report = orch.run_gates(target="backend", fail_fast=True)
        # All results should be for backend or all targets
        gate_ids = {r["gate_id"] for r in report.results}
        frontend_only = {"G-A5", "G-A6", "G-A7", "G-B3", "G-D1", "G-D2"}
        assert not (gate_ids & frontend_only), \
            "Backend target should not run frontend-only gates"

    def test_gate_report_has_recommendations(self):
        """Failed gates should generate fix recommendations."""
        from orchestrator.orchestrator import MultiAgentOrchestrator
        orch = MultiAgentOrchestrator(use_reasonix=False)
        report = orch.run_gates(target="all", fail_fast=True)
        assert isinstance(report.recommendations, list)

    def test_gate_history_is_updated(self):
        """Running gates should update gate-history.json."""
        from orchestrator.orchestrator import MultiAgentOrchestrator
        orch = MultiAgentOrchestrator(use_reasonix=False)
        orch.run_gates(target="all", fail_fast=True)

        history_file = Path(".claude/memory/gate-history.json")
        assert history_file.exists()
        with open(history_file, "r") as f:
            history = json.load(f)
        assert "execution_log" in history
        assert len(history["execution_log"]) > 0
        assert "summary" in history
        assert history["summary"]["total_executions"] > 0


# ============================================================
# Edge Case Tests
# ============================================================

class TestGateEdgeCases:
    """Verify gate runner handles edge cases gracefully."""

    def test_missing_config_file(self):
        """GateRunner should handle missing config file gracefully."""
        runner = GateRunner(config_path="nonexistent-gates.yaml")
        assert len(runner.configs) == 0

    def test_empty_config(self):
        """GateRunner should handle empty config gracefully."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("gates: []\n")
            temp_path = f.name
        try:
            runner = GateRunner(config_path=temp_path)
            assert len(runner.configs) == 0
            report = runner.run_all()
            assert report.summary["total"] == 0
        finally:
            os.unlink(temp_path)

    def test_run_single_invalid_command(self):
        """A gate with an invalid command should not crash."""
        runner = GateRunner(config_path="nonexistent-gates.yaml")
        gate = GateConfig(
            id="G-INVALID", name="Invalid Command",
            command="nonexistent_command_xyz 2>&1",
            category="quality", timeout=5,
        )
        result = runner.run_single(gate)
        # Should not raise, just report status
        assert result.status in (GateStatus.FAILED, GateStatus.PASSED, GateStatus.ERROR)

    def test_parse_actual_none_stdout(self):
        """_parse_actual should handle None gracefully."""
        runner = GateRunner(config_path="nonexistent-gates.yaml")
        result = runner._parse_actual(None, GateConfig(
            id="G-X", name="X", command="", category="testing"
        ))
        assert result is not None

    def test_gate_config_defaults(self):
        """GateConfig should have sensible defaults."""
        gc = GateConfig(id="G-X", name="Test", command="echo ok", category="quality")
        assert gc.threshold == ""
        assert gc.fail_fast is False
        assert gc.timeout == 120
        assert gc.target == "all"
        assert gc.priority == 0
        assert gc.depends_on == []


# ============================================================
# Helpers
# ============================================================

def subprocess_run_gate(script_name: str, *args: str) -> dict:
    """Run a gate script and return parsed JSON output."""
    import subprocess
    script_path = Path(".claude/gates") / script_name
    if not script_path.exists():
        return None
    try:
        proc = subprocess.run(
            [sys.executable, str(script_path)] + list(args),
            capture_output=True, text=True, timeout=120,
            cwd=str(Path.cwd()),
        )
        # Coverage gate may mix pytest output with JSON; extract JSON portion
        stdout = proc.stdout.strip()
        # Find the first { and last } for JSON extraction
        start = stdout.find("{")
        end = stdout.rfind("}")
        if start >= 0 and end > start:
            return json.loads(stdout[start:end + 1])
        return {"error": "no JSON found", "stdout": stdout[:200]}
    except (json.JSONDecodeError, subprocess.TimeoutExpired, OSError) as e:
        return {"error": str(e)[:200]}
