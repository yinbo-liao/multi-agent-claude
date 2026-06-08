"""OpenSpec-to-Task generator.

Converts OpenSpec YAML specification documents into structured task
lists with auto-classification, dependency ordering, and RACI assignments.
Integrates with the TaskClassifier for intelligent routing.

Architecture:
    SpecToTasks
      ├── parse_spec(yaml_path) → List[TaskSpec]
      ├── generate_tasks(spec_dict) → List[TaskDict]
      ├── _extract_endpoint_tasks() → backend API tasks
      ├── _extract_db_tasks() → migration tasks
      ├── _extract_frontend_tasks() → component/page tasks
      ├── _extract_test_tasks() → test tasks
      └── _assign_dependencies() → topological order

Usage:
    from orchestrator.lib.spec_to_tasks import SpecToTasks

    generator = SpecToTasks()
    tasks = generator.generate_from_spec("specs/FEAT-001.yaml")
    for task in tasks:
        print(f"{task['id']}: {task['classification']} → {task['agent']}")
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from orchestrator.lib.task_classifier import TaskClassifier, ClassificationResult


@dataclass
class TaskSpec:
    """Intermediate task representation before final classification."""
    id: str
    agent: str
    description: str
    dependencies: List[str] = field(default_factory=list)
    acceptance: str = ""
    target_files: List[str] = field(default_factory=list)
    classification: str = ""
    provider: str = ""
    complexity: float = 0.0
    raci: Dict[str, str] = field(default_factory=dict)


class SpecToTasks:
    """Converts OpenSpec YAML documents to structured task lists.

    Reads an OpenSpec YAML, extracts all implementation tasks,
    auto-classifies them for hybrid routing, and assigns
    dependencies and RACI roles.
    """

    def __init__(self, classifier: Optional[TaskClassifier] = None):
        """Initialize the generator.

        Args:
            classifier: Optional TaskClassifier instance. Creates one if None.
        """
        self.classifier = classifier or TaskClassifier()

    # ---- Public API ----

    def generate_from_spec(self, spec_path: str) -> List[Dict[str, Any]]:
        """Generate a task list from an OpenSpec YAML file.

        Args:
            spec_path: Path to the OpenSpec YAML file.

        Returns:
            List of task dicts with id, agent, description, classification, etc.
        """
        path = Path(spec_path)
        if not path.exists():
            raise FileNotFoundError(f"Spec file not found: {spec_path}")

        with open(path, "r", encoding="utf-8") as f:
            spec = yaml.safe_load(f) or {}

        return self.generate_from_dict(spec)

    def generate_from_dict(self, spec: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate a task list from a parsed OpenSpec dict.

        Args:
            spec: Parsed OpenSpec dictionary.

        Returns:
            List of task dicts ready for orchestrator consumption.
        """
        tasks: List[TaskSpec] = []
        meta = spec.get("meta", {})
        feature_id = meta.get("id", "FEAT-XXX")
        functional = spec.get("functional", {})
        raci = spec.get("raci", {})

        # Extract tasks from each section
        self._extract_endpoint_tasks(tasks, functional, feature_id, raci)
        self._extract_db_tasks(tasks, functional, feature_id, raci)
        self._extract_frontend_tasks(tasks, functional, feature_id, raci)
        self._extract_test_tasks(tasks, functional, feature_id, raci)
        self._extract_error_scenario_tasks(tasks, spec, feature_id, raci)

        # Assign dependencies
        self._assign_dependencies(tasks)

        # Classify each task
        for task in tasks:
            result = self.classifier.classify(
                task_description=task.description,
                target_files=task.target_files,
                task_agent=task.agent,
            )
            task.classification = result.classification
            task.provider = result.recommended_provider
            task.complexity = result.complexity_score

        # Convert to dicts for orchestrator
        return [self._task_to_dict(t) for t in tasks]

    # ---- Task Extraction ----

    def _extract_endpoint_tasks(
        self, tasks: List[TaskSpec], functional: Dict, feature_id: str, raci: Dict
    ) -> None:
        """Extract backend API endpoint implementation tasks."""
        endpoints = functional.get("api_endpoints", [])
        if not isinstance(endpoints, list):
            return

        for i, ep in enumerate(endpoints):
            if not isinstance(ep, dict):
                continue
            ep_id = ep.get("id", f"API-{i + 1:03d}")
            method = ep.get("method", "GET")
            path = ep.get("path", "/api/v1/unknown")

            task = TaskSpec(
                id=f"{feature_id}-BE-{i + 1:02d}",
                agent="coder",
                description=(
                    f"Implement {method} {path} endpoint: "
                    f"{ep.get('description', ep.get('summary', ''))}"
                ).strip(),
                target_files=[f"src/api/{path.strip('/').replace('/', '_')}.py"],
                raci=raci.get("backend_coding", {}),
            )
            tasks.append(task)

    def _extract_db_tasks(
        self, tasks: List[TaskSpec], functional: Dict, feature_id: str, raci: Dict
    ) -> None:
        """Extract database migration tasks."""
        db_changes = functional.get("database_changes", [])
        if not isinstance(db_changes, list) or not db_changes:
            return

        for i, change in enumerate(db_changes):
            if not isinstance(change, dict):
                continue
            table = change.get("table", "unknown")
            operations = change.get("operations", [])
            op_descriptions = []
            for op in (operations if isinstance(operations, list) else []):
                if isinstance(op, dict):
                    col = op.get("column", {}).get("name", "?") if isinstance(op.get("column"), dict) else "?"
                    op_descriptions.append(f"{op.get('type', 'modify')} {col}")

            task = TaskSpec(
                id=f"{feature_id}-DB-{i + 1:02d}",
                agent="coder",  # Routes to db-agent via orchestrator
                description=(
                    f"Create database migration for table '{table}': "
                    f"{', '.join(op_descriptions) if op_descriptions else 'schema change'}"
                ),
                target_files=[f"alembic/versions/xxx_{table}_migration.py"],
                raci=raci.get("db_migration", {}),
            )
            tasks.append(task)

    def _extract_frontend_tasks(
        self, tasks: List[TaskSpec], functional: Dict, feature_id: str, raci: Dict
    ) -> None:
        """Extract frontend component and page tasks."""
        components = functional.get("frontend_components", [])
        if isinstance(components, list):
            for i, comp in enumerate(components):
                if not isinstance(comp, dict):
                    continue
                comp_name = comp.get("name", "UnknownComponent")
                comp_type = comp.get("type", "client")

                task = TaskSpec(
                    id=f"{feature_id}-FE-{i + 1:02d}",
                    agent="coder",  # Routes to frontend-dev via orchestrator
                    description=(
                        f"Build {comp_type} component '{comp_name}': "
                        f"{comp.get('description', comp.get('purpose', ''))}"
                    ).strip(),
                    target_files=[
                        f"frontend/src/components/{comp_name}.tsx",
                        f"frontend/src/components/{comp_name}.test.tsx",
                    ],
                    raci=raci.get("frontend_coding", {}),
                )
                tasks.append(task)

        # Page tasks
        page = functional.get("page", {})
        if isinstance(page, dict) and page:
            route = page.get("route", "/")
            task = TaskSpec(
                id=f"{feature_id}-PG-01",
                agent="coder",
                description=(
                    f"Implement page at route '{route}': "
                    f"{page.get('metadata', {}).get('title', '')}"
                ).strip(),
                target_files=[
                    f"frontend/src/app{route}/page.tsx",
                    f"frontend/src/app{route}/layout.tsx",
                ],
                raci=raci.get("frontend_coding", {}),
            )
            tasks.append(task)

    def _extract_test_tasks(
        self, tasks: List[TaskSpec], functional: Dict, feature_id: str, raci: Dict
    ) -> None:
        """Extract test generation tasks."""
        endpoints = functional.get("api_endpoints", [])
        components = functional.get("frontend_components", [])
        has_db = bool(functional.get("database_changes", []))

        # Backend API tests
        if isinstance(endpoints, list) and endpoints:
            tasks.append(TaskSpec(
                id=f"{feature_id}-BT-01",
                agent="tester",
                description=(
                    f"Write integration and unit tests for {len(endpoints)} API endpoint(s). "
                    f"Cover all success and error scenarios defined in the spec."
                ),
                dependencies=[
                    t.id for t in tasks if t.id.startswith(f"{feature_id}-BE-")
                ],
                target_files=[f"tests/test_{feature_id.lower()}_api.py"],
                raci=raci.get("testing", {}),
            ))

        # Database migration tests
        if has_db:
            tasks.append(TaskSpec(
                id=f"{feature_id}-DT-01",
                agent="tester",
                description=(
                    "Write tests for database migration: verify upgrade/downgrade cycle, "
                    "check indexes, validate data integrity."
                ),
                dependencies=[
                    t.id for t in tasks if t.id.startswith(f"{feature_id}-DB-")
                ],
                target_files=[f"tests/test_{feature_id.lower()}_migration.py"],
                raci=raci.get("testing", {}),
            ))

        # Frontend component tests
        if isinstance(components, list) and components:
            tasks.append(TaskSpec(
                id=f"{feature_id}-FT-01",
                agent="tester",
                description=(
                    f"Write unit tests for {len(components)} frontend component(s). "
                    f"Cover rendering, user interaction, and accessibility."
                ),
                dependencies=[
                    t.id for t in tasks if t.id.startswith(f"{feature_id}-FE-")
                ],
                target_files=[f"frontend/src/components/__tests__/"],
                raci=raci.get("testing", {}),
            ))

    def _extract_error_scenario_tasks(
        self, tasks: List[TaskSpec], spec: Dict, feature_id: str, raci: Dict
    ) -> None:
        """Extract tasks for error scenario testing."""
        error_scenarios = spec.get("error_scenarios", [])
        if not isinstance(error_scenarios, list) or not error_scenarios:
            return

        # If there are complex error scenarios, create a dedicated error-test task
        complex_errors = [
            e for e in error_scenarios
            if isinstance(e, dict) and len(e.get("handling", "")) > 50
        ]
        if complex_errors:
            tasks.append(TaskSpec(
                id=f"{feature_id}-ET-01",
                agent="tester",
                description=(
                    f"Implement error scenario tests for {len(complex_errors)} edge cases: "
                    f"{', '.join(e.get('scenario', '?')[:40] for e in complex_errors[:3])}"
                ),
                dependencies=[
                    t.id for t in tasks if t.id.startswith(f"{feature_id}-BE-")
                ],
                target_files=[f"tests/test_{feature_id.lower()}_errors.py"],
                raci=raci.get("testing", {}),
            ))

    # ---- Dependencies ----

    def _assign_dependencies(self, tasks: List[TaskSpec]) -> None:
        """Assign cross-section dependencies following build order.

        Order: DB migrations → Backend API → Frontend → Tests
        """
        db_ids = [t.id for t in tasks if "-DB-" in t.id]
        be_ids = [t.id for t in tasks if "-BE-" in t.id]
        fe_ids = [t.id for t in tasks if "-FE-" in t.id or "-PG-" in t.id]

        for task in tasks:
            if "-BE-" in task.id:
                # Backend depends on DB
                for db_id in db_ids:
                    if db_id not in task.dependencies:
                        task.dependencies.append(db_id)
            elif "-FE-" in task.id or "-PG-" in task.id:
                # Frontend depends on backend API
                for be_id in be_ids:
                    if be_id not in task.dependencies:
                        task.dependencies.append(be_id)
            elif "-BT-" in task.id or "-ET-" in task.id:
                # Backend tests depend on backend
                for be_id in be_ids:
                    if be_id not in task.dependencies:
                        task.dependencies.append(be_id)
            elif "-FT-" in task.id:
                # Frontend tests depend on frontend
                for fe_id in fe_ids:
                    if fe_id not in task.dependencies:
                        task.dependencies.append(fe_id)

    # ---- Helpers ----

    def _task_to_dict(self, task: TaskSpec) -> Dict[str, Any]:
        """Convert a TaskSpec to a dict compatible with the orchestrator."""
        return {
            "id": task.id,
            "agent": task.agent,
            "description": task.description,
            "dependencies": task.dependencies,
            "acceptance": task.acceptance,
            "target_files": task.target_files,
            "classification": task.classification,
            "provider": task.provider,
            "complexity": task.complexity,
            "raci": task.raci,
        }

    def get_task_summary(self, tasks: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate a summary of generated tasks.

        Args:
            tasks: List of task dicts from generate_from_spec/ generate_from_dict.

        Returns:
            Summary dict with counts by type, classification, and dependency graph.
        """
        by_agent: Dict[str, int] = {}
        by_classification: Dict[str, int] = {}
        total_complexity = 0.0

        for t in tasks:
            agent = t.get("agent", "unknown")
            by_agent[agent] = by_agent.get(agent, 0) + 1
            cls = t.get("classification", "UNKNOWN")
            by_classification[cls] = by_classification.get(cls, 0) + 1
            total_complexity += t.get("complexity", 0.0)

        return {
            "total_tasks": len(tasks),
            "by_agent": by_agent,
            "by_classification": by_classification,
            "avg_complexity": round(total_complexity / max(len(tasks), 1), 2),
            "dependency_graph": {
                t["id"]: t.get("dependencies", []) for t in tasks
            },
        }
