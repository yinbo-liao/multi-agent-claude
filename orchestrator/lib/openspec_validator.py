"""OpenSpec YAML schema validator.

Validates OpenSpec specification documents against required structure,
completeness rules, and non-functional requirement measurability.
Follows the OpenSpec format defined in MULTI_MODEL_SUBAGENT_GUIDE.md.

Usage:
    from orchestrator.lib.openspec_validator import OpenSpecValidator

    validator = OpenSpecValidator()
    result = validator.validate("specs/FEAT-001.yaml")
    if result.is_valid:
        print("Spec is valid")
    else:
        for issue in result.issues:
            print(f"[{issue.severity}] {issue.message}")
"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml


# ------------------------------------------------------------------
# Data classes
# ------------------------------------------------------------------

@dataclass
class ValidationIssue:
    """A single validation issue found in an OpenSpec document."""
    severity: str  # "error" | "warning"
    section: str    # Which section the issue is in (e.g., "meta", "functional")
    field: str      # Which field has the issue
    message: str    # Human-readable description
    fix_suggestion: str = ""  # How to resolve the issue


@dataclass
class ValidationResult:
    """Result of validating an OpenSpec document."""
    spec_path: str
    is_valid: bool
    issues: List[ValidationIssue] = field(default_factory=list)
    warnings: List[ValidationIssue] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        return len(self.issues)

    @property
    def warning_count(self) -> int:
        return len(self.warnings)


# ------------------------------------------------------------------
# Required structure
# ------------------------------------------------------------------

# Top-level sections every spec MUST have
REQUIRED_SECTIONS = [
    "meta",
    "functional",
    "non_functional",
    "error_scenarios",
]

# Required fields in the meta section
REQUIRED_META_FIELDS = [
    "id",
    "title",
    "author",
    "version",
    "status",
]

# Valid status values
VALID_STATUSES = frozenset({
    "draft", "approved", "implemented", "deprecated",
})

# Required sub-sections in functional
REQUIRED_FUNCTIONAL_SECTIONS = [
    "user_stories",
    "api_endpoints",
]

# Required fields in each API endpoint
REQUIRED_ENDPOINT_FIELDS = [
    "id", "method", "path", "authentication",
    "request", "response",
]

# Required fields in non_functional
REQUIRED_NFR_SECTIONS = [
    "performance",
    "security",
    "maintainability",
]

# Pre-compiled patterns for NFR measurability check
NFR_MEASURABLE_PATTERN = re.compile(
    r"[<>=]+\s*\d+"
)
NFR_MEASUREMENT_TOOLS = frozenset({
    "locust", "lighthouse", "lighthouse ci", "pytest",
    "vitest", "playwright", "k6", "artillery", "jmeter",
    "benchmark", "profiler", "explain analyze", "vite-bundle-analyzer",
    "axe-core", "bandit", "safety", "npm audit", "trufflehog",
    "schemathesis", "custom script", "code review",
})

# Valid HTTP methods
VALID_HTTP_METHODS = frozenset({
    "GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS",
})

# Valid database operations
VALID_DB_OPERATIONS = frozenset({
    "add_column", "modify_column", "drop_column",
    "add_index", "drop_index", "add_constraint",
    "drop_constraint", "create_table", "drop_table",
    "rename_column", "rename_table",
})


# ------------------------------------------------------------------
# Validator
# ------------------------------------------------------------------

class OpenSpecValidator:
    """Validates OpenSpec YAML documents for structural completeness.

    Checks that specs have all required sections, that NFRs have
    measurable targets, that API endpoints are fully specified,
    and that error scenarios include handling and test strategies.
    """

    def __init__(self, spec_dir: Optional[str] = None):
        """Initialize the validator.

        Args:
            spec_dir: Root directory for spec files. Defaults to 'specs/'
                relative to project root.
        """
        self.spec_dir = Path(spec_dir) if spec_dir else Path("specs")

    # ---- Public API ----

    def validate(self, spec_path: str) -> ValidationResult:
        """Validate an OpenSpec YAML file.

        Args:
            spec_path: Path to the spec YAML file.

        Returns:
            ValidationResult with is_valid flag and issue list.
        """
        path = Path(spec_path)
        result = ValidationResult(spec_path=str(path), is_valid=True)

        # Parse YAML
        try:
            with open(path, "r", encoding="utf-8") as f:
                spec = yaml.safe_load(f)
        except FileNotFoundError:
            result.issues.append(ValidationIssue(
                severity="error", section="file", field="path",
                message=f"Spec file not found: {path}",
                fix_suggestion="Check the file path and try again.",
            ))
            result.is_valid = False
            return result
        except yaml.YAMLError as e:
            result.issues.append(ValidationIssue(
                severity="error", section="file", field="syntax",
                message=f"Invalid YAML: {e}",
                fix_suggestion="Fix YAML syntax errors and re-validate.",
            ))
            result.is_valid = False
            return result

        if not isinstance(spec, dict):
            result.issues.append(ValidationIssue(
                severity="error", section="file", field="root",
                message="Spec root must be a mapping/dict, got: " + type(spec).__name__,
                fix_suggestion="Ensure the YAML file starts with key-value pairs.",
            ))
            result.is_valid = False
            return result

        # Run validation checks
        self._check_required_sections(spec, result)
        self._check_meta(spec.get("meta", {}), result)
        self._check_functional(spec.get("functional", {}), result)
        self._check_non_functional(spec.get("non_functional", {}), result)
        self._check_error_scenarios(spec.get("error_scenarios", []), result)
        self._check_raci_if_present(spec.get("raci", {}), result)

        # Update is_valid based on error count
        result.is_valid = len(result.issues) == 0
        return result

    def validate_template(self, template_name: str) -> ValidationResult:
        """Validate a named template from the templates directory.

        Args:
            template_name: Template filename (e.g., 'api-endpoint.yaml').

        Returns:
            ValidationResult for the template.
        """
        template_path = self.spec_dir / "templates" / template_name
        return self.validate(str(template_path))

    def validate_all_specs(self) -> List[ValidationResult]:
        """Validate all YAML spec files in the specs directory.

        Returns:
            List of ValidationResult, one per spec file found.
        """
        results = []
        if not self.spec_dir.exists():
            return results

        for yaml_file in sorted(self.spec_dir.glob("*.yaml")):
            if yaml_file.parent.name == "templates":
                continue  # Skip templates directory
            results.append(self.validate(str(yaml_file)))

        return results

    # ---- Section checks ----

    def _check_required_sections(self, spec: Dict, result: ValidationResult) -> None:
        """Check that all required top-level sections are present."""
        for section in REQUIRED_SECTIONS:
            if section not in spec:
                result.issues.append(ValidationIssue(
                    severity="error", section=section, field="presence",
                    message=f"Missing required section: '{section}'",
                    fix_suggestion=f"Add a '{section}' section to the spec.",
                ))

    def _check_meta(self, meta: Dict, result: ValidationResult) -> None:
        """Validate the meta section."""
        if not isinstance(meta, dict):
            return

        for field in REQUIRED_META_FIELDS:
            if field not in meta:
                result.issues.append(ValidationIssue(
                    severity="error", section="meta", field=field,
                    message=f"Missing required meta field: '{field}'",
                    fix_suggestion=f"Add '{field}' to the meta section.",
                ))

        # Validate status value
        status = meta.get("status", "")
        if status and status not in VALID_STATUSES:
            result.issues.append(ValidationIssue(
                severity="error", section="meta", field="status",
                message=f"Invalid status '{status}'. Must be one of: {sorted(VALID_STATUSES)}",
                fix_suggestion=f"Change status to one of: {', '.join(sorted(VALID_STATUSES))}",
            ))

        # Warn if version is not semver-like
        version = meta.get("version", "")
        if version and not re.match(r"^\d+\.\d+\.\d+", str(version)):
            result.warnings.append(ValidationIssue(
                severity="warning", section="meta", field="version",
                message=f"Version '{version}' does not look like semver (x.y.z)",
                fix_suggestion="Use semantic versioning format: MAJOR.MINOR.PATCH",
            ))

    def _check_functional(self, functional: Dict, result: ValidationResult) -> None:
        """Validate the functional section."""
        if not isinstance(functional, dict):
            return

        # Check user stories
        stories = functional.get("user_stories", [])
        if not isinstance(stories, list):
            result.issues.append(ValidationIssue(
                severity="error", section="functional", field="user_stories",
                message="user_stories must be a list",
                fix_suggestion="Define user_stories as a YAML list.",
            ))
        elif len(stories) == 0:
            result.warnings.append(ValidationIssue(
                severity="warning", section="functional", field="user_stories",
                message="No user stories defined",
                fix_suggestion="Add at least one user story with acceptance criteria.",
            ))
        else:
            for i, story in enumerate(stories):
                if isinstance(story, dict):
                    if "acceptance_criteria" not in story:
                        result.issues.append(ValidationIssue(
                            severity="error", section="functional",
                            field=f"user_stories[{i}]",
                            message="User story missing acceptance_criteria",
                            fix_suggestion="Add acceptance_criteria to each user story.",
                        ))

        # Check API endpoints
        endpoints = functional.get("api_endpoints", [])
        if not isinstance(endpoints, list):
            result.issues.append(ValidationIssue(
                severity="error", section="functional", field="api_endpoints",
                message="api_endpoints must be a list",
                fix_suggestion="Define api_endpoints as a YAML list.",
            ))
        else:
            for i, ep in enumerate(endpoints):
                if isinstance(ep, dict):
                    self._check_endpoint(ep, i, result)

        # Check database changes if present
        db_changes = functional.get("database_changes", [])
        if isinstance(db_changes, list):
            for i, change in enumerate(db_changes):
                if isinstance(change, dict):
                    self._check_db_change(change, i, result)

        # Check frontend components if present
        components = functional.get("frontend_components", [])
        if isinstance(components, list):
            for i, comp in enumerate(components):
                if isinstance(comp, dict):
                    if "name" not in comp:
                        result.issues.append(ValidationIssue(
                            severity="error", section="functional",
                            field=f"frontend_components[{i}]",
                            message="Component missing 'name' field",
                            fix_suggestion="Add a 'name' field to the component spec.",
                        ))

    def _check_endpoint(self, ep: Dict, index: int, result: ValidationResult) -> None:
        """Validate a single API endpoint definition."""
        ep_id = ep.get("id", f"[{index}]")

        for field in REQUIRED_ENDPOINT_FIELDS:
            if field not in ep:
                result.issues.append(ValidationIssue(
                    severity="error", section="functional",
                    field=f"api_endpoints.{ep_id}.{field}",
                    message=f"Endpoint '{ep_id}' missing required field: '{field}'",
                    fix_suggestion=f"Add '{field}' to endpoint {ep_id}.",
                ))

        method = ep.get("method", "")
        if method and str(method).upper() not in VALID_HTTP_METHODS:
            result.issues.append(ValidationIssue(
                severity="error", section="functional",
                field=f"api_endpoints.{ep_id}.method",
                message=f"Invalid HTTP method '{method}'",
                fix_suggestion=f"Use one of: {', '.join(sorted(VALID_HTTP_METHODS))}",
            ))

        # Check response has success and errors
        response = ep.get("response", {})
        if isinstance(response, dict):
            if "success" not in response:
                result.issues.append(ValidationIssue(
                    severity="error", section="functional",
                    field=f"api_endpoints.{ep_id}.response",
                    message="Endpoint response missing 'success' definition",
                    fix_suggestion="Define the success response (status and body).",
                ))
            if "errors" not in response:
                result.warnings.append(ValidationIssue(
                    severity="warning", section="functional",
                    field=f"api_endpoints.{ep_id}.response",
                    message="Endpoint response has no error definitions",
                    fix_suggestion="Define common error responses (401, 403, 422, 500).",
                ))

    def _check_db_change(self, change: Dict, index: int, result: ValidationResult) -> None:
        """Validate a single database change definition."""
        table = change.get("table", f"[{index}]")
        operations = change.get("operations", [])
        if not isinstance(operations, list) or len(operations) == 0:
            result.issues.append(ValidationIssue(
                severity="error", section="functional",
                field=f"database_changes.{table}",
                message=f"Database change on '{table}' has no operations",
                fix_suggestion="Define at least one operation for the migration.",
            ))
            return

        for i, op in enumerate(operations):
            if isinstance(op, dict):
                op_type = op.get("type", "")
                if op_type and op_type not in VALID_DB_OPERATIONS:
                    result.warnings.append(ValidationIssue(
                        severity="warning", section="functional",
                        field=f"database_changes.{table}.operations[{i}]",
                        message=f"Unknown database operation type: '{op_type}'",
                        fix_suggestion=f"Consider using standard operations: {', '.join(sorted(VALID_DB_OPERATIONS))}",
                    ))

        # Check reversibility
        if "reversibility" not in change:
            result.warnings.append(ValidationIssue(
                severity="warning", section="functional",
                field=f"database_changes.{table}",
                message=f"Database change on '{table}' has no reversibility notes",
                fix_suggestion="Document downgrade steps and data loss risk.",
            ))

    def _check_non_functional(self, nfr: Dict, result: ValidationResult) -> None:
        """Validate the non_functional requirements section."""
        if not isinstance(nfr, dict):
            return

        for section in REQUIRED_NFR_SECTIONS:
            if section not in nfr:
                result.issues.append(ValidationIssue(
                    severity="error", section="non_functional", field=section,
                    message=f"Missing NFR section: '{section}'",
                    fix_suggestion=f"Add '{section}' requirements to the spec.",
                ))

        # Check performance requirements have measurable targets
        perf = nfr.get("performance", [])
        if isinstance(perf, list):
            for i, req in enumerate(perf):
                if isinstance(req, dict):
                    target = str(req.get("target", ""))
                    if not NFR_MEASURABLE_PATTERN.search(target):
                        result.issues.append(ValidationIssue(
                            severity="error", section="non_functional",
                            field=f"performance[{i}]",
                            message=f"Performance target '{target}' is not measurable. "
                                    f"Must include comparison operator and number.",
                            fix_suggestion="Specify target as e.g. '< 300' or '<= 200ms'.",
                        ))
                    measurement = str(req.get("measurement", "")).lower()
                    if measurement and not any(
                        tool in measurement for tool in NFR_MEASUREMENT_TOOLS
                    ):
                        result.warnings.append(ValidationIssue(
                            severity="warning", section="non_functional",
                            field=f"performance[{i}]",
                            message=f"Unknown measurement tool: '{measurement}'",
                            fix_suggestion="Specify a well-known measurement tool.",
                        ))

        # Check security requirements have verification methods
        security = nfr.get("security", [])
        if isinstance(security, list):
            for i, req in enumerate(security):
                if isinstance(req, dict):
                    if "verification" not in req:
                        result.issues.append(ValidationIssue(
                            severity="error", section="non_functional",
                            field=f"security[{i}]",
                            message="Security requirement missing 'verification' method",
                            fix_suggestion="Add how this security requirement will be verified.",
                        ))

    def _check_error_scenarios(self, scenarios: Any, result: ValidationResult) -> None:
        """Validate error scenarios have handling and test strategies."""
        if not isinstance(scenarios, list):
            result.issues.append(ValidationIssue(
                severity="error", section="error_scenarios", field="type",
                message="error_scenarios must be a list",
                fix_suggestion="Define error_scenarios as a YAML list.",
            ))
            return

        if len(scenarios) == 0:
            result.warnings.append(ValidationIssue(
                severity="warning", section="error_scenarios", field="count",
                message="No error scenarios defined",
                fix_suggestion="Document at least the most common failure modes.",
            ))
            return

        for i, scenario in enumerate(scenarios):
            if not isinstance(scenario, dict):
                result.issues.append(ValidationIssue(
                    severity="error", section="error_scenarios",
                    field=f"[{i}]",
                    message="Error scenario must be a mapping with 'scenario', 'handling', and 'test'",
                    fix_suggestion="Define the error scenario as a dict.",
                ))
                continue

            for field in ("scenario", "handling", "test"):
                if field not in scenario:
                    result.issues.append(ValidationIssue(
                        severity="error", section="error_scenarios",
                        field=f"[{i}].{field}",
                        message=f"Error scenario missing '{field}' field",
                        fix_suggestion=f"Add '{field}' describing what happens and how to test it.",
                    ))

    def _check_raci_if_present(self, raci: Dict, result: ValidationResult) -> None:
        """Validate RACI matrix if included in the spec."""
        if not isinstance(raci, dict) or not raci:
            return

        for task_name, roles in raci.items():
            if not isinstance(roles, dict):
                result.issues.append(ValidationIssue(
                    severity="error", section="raci", field=task_name,
                    message=f"RACI entry '{task_name}' must be a dict with R/A/C/I keys",
                    fix_suggestion="Define R, A, C, I roles for this task.",
                ))
                continue

            # Must have exactly one Accountable
            accountable = roles.get("A") or roles.get("a")
            if not accountable:
                result.issues.append(ValidationIssue(
                    severity="error", section="raci", field=f"{task_name}.A",
                    message=f"RACI task '{task_name}' missing Accountable (A)",
                    fix_suggestion="Assign exactly one Accountable role.",
                ))
            elif isinstance(accountable, list) and len(accountable) > 1:
                result.issues.append(ValidationIssue(
                    severity="error", section="raci", field=f"{task_name}.A",
                    message=f"RACI task '{task_name}' has multiple Accountable roles",
                    fix_suggestion="Each task must have exactly one Accountable.",
                ))

            # Must have at least one Responsible
            responsible = roles.get("R") or roles.get("r")
            if not responsible:
                result.issues.append(ValidationIssue(
                    severity="error", section="raci", field=f"{task_name}.R",
                    message=f"RACI task '{task_name}' missing Responsible (R)",
                    fix_suggestion="Assign at least one Responsible role.",
                ))

    # ---- Convenience methods ----

    @staticmethod
    def quick_check(spec_path: str) -> Tuple[bool, str]:
        """Quick validation returning (is_valid, summary).

        Args:
            spec_path: Path to the spec file.

        Returns:
            Tuple of (is_valid, summary_string).
        """
        validator = OpenSpecValidator()
        result = validator.validate(spec_path)
        if result.is_valid:
            summary = "Spec is valid"
            if result.warnings:
                summary += f" ({result.warning_count} warnings)"
            return True, summary
        else:
            return False, f"Spec has {result.error_count} error(s) and {result.warning_count} warning(s)"

    @staticmethod
    def validate_dict(spec: Dict) -> ValidationResult:
        """Validate a spec that's already been parsed as a dict.

        Args:
            spec: Parsed OpenSpec dict.

        Returns:
            ValidationResult with full details.
        """
        result = ValidationResult(spec_path="<dict>", is_valid=True)
        validator = OpenSpecValidator()
        validator._check_required_sections(spec, result)
        validator._check_meta(spec.get("meta", {}), result)
        validator._check_functional(spec.get("functional", {}), result)
        validator._check_non_functional(spec.get("non_functional", {}), result)
        validator._check_error_scenarios(spec.get("error_scenarios", []), result)
        validator._check_raci_if_present(spec.get("raci", {}), result)
        result.is_valid = len(result.issues) == 0
        return result
