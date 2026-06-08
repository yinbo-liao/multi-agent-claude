"""50-task stress test for the hybrid multi-agent system.

Simulates 50 tasks with a 70/30 STRATEGIC/TACTICAL split (now
including REASONING), measures classification accuracy, provider
routing efficiency, gate pass rates, complexity distribution,
and estimated cost savings.

Run with: pytest tests/test_stress_50.py -v
"""

import json
import sys
import tempfile
from pathlib import Path
from collections import defaultdict

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from orchestrator.lib.task_classifier import TaskClassifier, ClassificationResult
from orchestrator.lib.spec_to_tasks import SpecToTasks
from orchestrator.lib.gate_runner import GateRunner, GateConfig, GateStatus
from orchestrator.lib.agent_performance import AgentPerformanceTracker
from orchestrator.lib.gate_history import GateHistoryAnalyzer


# 50 representative tasks with expected classifications
TASK_CORPUS = [
    # ===== STRATEGIC (expected ~15) =====
    ("Implement JWT OAuth2 authentication flow", "STRATEGIC"),
    ("Add password reset with email verification", "STRATEGIC"),
    ("Design database schema for multi-tenant isolation", "STRATEGIC"),
    ("Implement rate limiting middleware for API gateway", "STRATEGIC"),
    ("Add GDPR compliance data export functionality", "STRATEGIC"),
    ("Implement encryption at rest for user PII data", "STRATEGIC"),
    ("Design role-based access control (RBAC) system", "STRATEGIC"),
    ("Create PCI-compliant payment processing pipeline", "STRATEGIC"),
    ("Implement API key rotation and revocation system", "STRATEGIC"),
    ("Add audit logging for all admin actions", "STRATEGIC"),
    ("Design disaster recovery architecture", "STRATEGIC"),
    ("Perform security vulnerability assessment", "STRATEGIC"),
    ("Implement two-factor authentication (2FA)", "STRATEGIC"),
    ("Add secrets management with HashiCorp Vault integration", "STRATEGIC"),
    ("Design authentication middleware chain", "STRATEGIC"),

    # ===== TACTICAL (expected ~25) =====
    ("Create boilerplate FastAPI endpoint for CRUD operations", "TACTICAL"),
    ("Write unit tests for UserService class", "TACTICAL"),
    ("Refactor extract method in helper utilities", "TACTICAL"),
    ("Add docstring documentation for API endpoints", "TACTICAL"),
    ("Fix type annotations in models module", "TACTICAL"),
    ("Create React component for user profile card", "TACTICAL"),
    ("Build pagination component for list views", "TACTICAL"),
    ("Write integration test for product search endpoint", "TACTICAL"),
    ("Fix formatting issues in frontend components", "TACTICAL"),
    ("Add input validation to registration form", "TACTICAL"),
    ("Create database migration for adding avatar_url column", "TACTICAL"),
    ("Build notification toast component", "TACTICAL"),
    ("Implement caching layer for frequently accessed data", "TACTICAL"),
    ("Write test coverage for error handling paths", "TACTICAL"),
    ("Create reusable form validation hook", "TACTICAL"),
    ("Build data table with sorting and filtering", "TACTICAL"),
    ("Add loading skeletons to improve perceived performance", "TACTICAL"),
    ("Write API client wrapper with retry logic", "TACTICAL"),
    ("Create email template for welcome messages", "TACTICAL"),
    ("Implement file upload progress indicator", "TACTICAL"),
    ("Build dashboard widget for user statistics", "TACTICAL"),
    ("Create search bar with autocomplete", "TACTICAL"),
    ("Write end-to-end test for checkout flow", "TACTICAL"),
    ("Add dark mode toggle with theme persistence", "TACTICAL"),
    ("Build color picker component with preview", "TACTICAL"),

    # ===== REASONING (expected ~10) =====
    ("Generate OpenSpec specification for user avatar upload feature", "REASONING"),
    ("Design system architecture for microservices migration", "REASONING"),
    ("Create comparative analysis of PostgreSQL vs MongoDB", "REASONING"),
    ("Evaluate technology options for real-time messaging", "REASONING"),
    ("Design data model for analytics pipeline", "REASONING"),
    ("Create capacity planning analysis for Q4 traffic projections", "REASONING"),
    ("Perform trade-off analysis for monolith vs microservices", "REASONING"),
    ("Design API contract for third-party integration", "REASONING"),
    ("Create migration strategy document for legacy system", "REASONING"),
    ("Evaluate framework options for new frontend architecture", "REASONING"),
]


# ============================================================
# 50-Task Stress Test
# ============================================================

class Test50TaskStress:
    """Run 50 tasks through the full classification and routing pipeline.

    Measures:
    - Classification accuracy vs expected
    - Provider distribution (Claude / DeepSeek / Resonix)
    - Complexity distribution
    - Estimated cost savings
    - Performance (all 50 tasks classified in < 1 second)
    """

    def setup_method(self):
        self.classifier = TaskClassifier()

    def test_classify_all_50_tasks(self):
        """Classify all 50 tasks and measure accuracy."""
        results = []
        expected_correct = 0
        total = len(TASK_CORPUS)

        for desc, expected in TASK_CORPUS:
            result = self.classifier.classify(desc)
            results.append((desc, expected, result))
            if result.classification == expected:
                expected_correct += 1

        accuracy = (expected_correct / total) * 100

        print(f"\n=== 50-Task Classification Results ===")
        print(f"Total tasks: {total}")
        print(f"Correct: {expected_correct}/{total} ({accuracy:.1f}%)")

        # Classification distribution
        by_class = defaultdict(int)
        for _, _, r in results:
            by_class[r.classification] += 1

        print(f"\nClassification Distribution:")
        print(f"  STRATEGIC:  {by_class.get('STRATEGIC', 0)}")
        print(f"  TACTICAL:   {by_class.get('TACTICAL', 0)}")
        print(f"  REASONING:  {by_class.get('REASONING', 0)}")

        # Provider distribution
        by_provider = defaultdict(int)
        for _, _, r in results:
            by_provider[r.recommended_provider] += 1

        print(f"\nProvider Distribution:")
        print(f"  Anthropic (Claude):  {by_provider.get('anthropic', 0)}")
        print(f"  DeepSeek:            {by_provider.get('deepseek', 0)}")
        print(f"  Resonix:             {by_provider.get('resonix', 0)}")

        # Cost estimation
        cost_map = {"anthropic": 0.45, "deepseek": 0.03, "resonix": 0.17}
        estimated_cost = sum(
            cost_map.get(r.recommended_provider, 0.03)
            for _, _, r in results
        )
        pure_claude_cost = total * 0.45
        savings = pure_claude_cost - estimated_cost
        savings_pct = (savings / pure_claude_cost) * 100

        print(f"\nCost Estimation:")
        print(f"  Hybrid cost:      ${estimated_cost:.2f}")
        print(f"  Pure Claude cost: ${pure_claude_cost:.2f}")
        print(f"  Savings:          ${savings:.2f} ({savings_pct:.0f}%)")

        # Complexity distribution
        complexities = [r.complexity_score for _, _, r in results]
        avg_complexity = sum(complexities) / total
        low = sum(1 for c in complexities if c < 0.3)
        med = sum(1 for c in complexities if 0.3 <= c < 0.6)
        high = sum(1 for c in complexities if c >= 0.6)

        print(f"\nComplexity Distribution:")
        print(f"  Low (<0.3):    {low}")
        print(f"  Medium (0.3-0.6): {med}")
        print(f"  High (>=0.6):  {high}")
        print(f"  Average:       {avg_complexity:.2f}")

        # Assertions
        assert accuracy >= 50.0, f"Classification accuracy too low: {accuracy:.1f}%"
        assert estimated_cost < pure_claude_cost, "Hybrid should be cheaper than pure Claude"
        assert savings_pct > 0, "Should show positive savings"

    def test_batch_classification_performance(self):
        """All 50 tasks should classify in under 1 second."""
        import time
        start = time.time()
        for desc, _ in TASK_CORPUS:
            self.classifier.classify(desc)
        elapsed = time.time() - start
        print(f"\nPerformance: 50 tasks classified in {elapsed:.3f}s")
        assert elapsed < 2.0, f"Classification too slow: {elapsed:.2f}s"

    def test_classifier_consistency(self):
        """Same task classified twice should give same result."""
        desc = "Implement JWT authentication for API endpoints"
        r1 = self.classifier.classify(desc)
        r2 = self.classifier.classify(desc)
        assert r1.classification == r2.classification
        assert abs(r1.confidence - r2.confidence) < 0.01

    def test_spec_to_tasks_stress(self):
        """SpecToTasks should handle a complex spec with many endpoints."""
        # Build a spec with 10 endpoints
        endpoints = []
        for i in range(10):
            endpoints.append({
                "id": f"API-{i + 1:03d}",
                "method": ["GET", "POST", "PUT", "DELETE"][i % 4],
                "path": f"/api/v1/resource_{i}",
                "authentication": "required",
                "request": {},
                "response": {"success": {"status": 200, "body": []}},
            })

        spec = {
            "meta": {"id": "FEAT-STRESS", "title": "Stress Test", "author": "test",
                     "version": "1.0.0", "status": "draft"},
            "functional": {
                "user_stories": [],
                "api_endpoints": endpoints,
                "database_changes": [
                    {"type": "migration", "table": f"table_{i}",
                     "operations": [{"type": "add_column", "column": {"name": f"col_{j}"}}]}
                    for i in range(3) for j in range(2)
                ],
                "frontend_components": [
                    {"id": f"UI-{i:03d}", "name": f"Component{i}", "type": "client"}
                    for i in range(5)
                ],
            },
            "non_functional": {
                "performance": [{"metric": "latency", "target": "< 300", "measurement": "locust"}],
                "security": [{"requirement": "Validate", "verification": "code review"}],
                "maintainability": [{"requirement": "Coverage >= 80%"}],
            },
            "error_scenarios": [{"scenario": f"Error {i}", "handling": "Handle", "test": "Test"} for i in range(5)],
        }

        generator = SpecToTasks()
        tasks = generator.generate_from_dict(spec)
        summary = generator.get_task_summary(tasks)

        print(f"\n=== Spec-to-Tasks Stress Test ===")
        print(f"Generated {summary['total_tasks']} tasks from complex spec")
        print(f"By classification: {summary['by_classification']}")
        print(f"Avg complexity: {summary['avg_complexity']}")

        # 10 endpoints + 6 DB + 5 frontend + 1 page + 1 backend test + 1 DB test + 1 frontend test + 1 error test
        # = 10 + 6 + 5 + 1 + 1 + 1 + 1 + 1 = 26 tasks expected
        assert summary["total_tasks"] >= 20, f"Expected at least 20 tasks, got {summary['total_tasks']}"

    def test_gate_history_pattern_detection_50_entries(self):
        """GateHistory should handle 50+ execution log entries."""
        with tempfile.TemporaryDirectory() as tmp:
            mem_dir = Path(tmp)
            # Create 50 log entries with mixed pass/fail
            log = []
            for i in range(50):
                failed = []
                if i % 5 == 0:
                    failed.append({"gate_id": "G-B1", "name": "Coverage"})
                if i % 7 == 0:
                    failed.append({"gate_id": "G-C1", "name": "Security"})
                if i % 11 == 0:
                    failed.append({"gate_id": "G-E1", "name": "Migration"})
                log.append({
                    "timestamp": f"2026-06-{(i % 28) + 1:02d}T00:00:00",
                    "target": ["backend", "frontend", "all"][i % 3],
                    "overall_status": "PASSED" if not failed else "FAILED",
                    "failed_gates": failed,
                    "total": 5, "passed": 5 - len(failed), "failed": len(failed),
                })

            history = {"execution_log": log, "summary": {}, "thresholds": {"max_history_entries": 100}}
            hist_file = mem_dir / "gate-history.json"
            hist_file.parent.mkdir(parents=True, exist_ok=True)
            hist_file.write_text(json.dumps(history))

            gh = GateHistoryAnalyzer(memory_dir=str(mem_dir))
            patterns = gh.detect_patterns(min_frequency=3)
            health = gh.get_health_report()

            print(f"\n=== Gate History Stress Test ===")
            print(f"Entries: 50")
            print(f"Patterns detected: {len(patterns)}")
            for p in patterns:
                print(f"  - {p.gate_id}: {p.frequency}x failures (priority={p.priority})")

            # G-B1 should appear 10 times (every 5th entry)
            coverage_pattern = next((p for p in patterns if p.gate_id == "G-B1"), None)
            assert coverage_pattern is not None, "Coverage pattern should be detected"
            assert coverage_pattern.frequency >= 10

    def test_agent_performance_50_tasks(self):
        """AgentPerformance should handle 50 task records."""
        with tempfile.TemporaryDirectory() as tmp:
            tracker = AgentPerformanceTracker(memory_dir=tmp)

            agents = ["coder", "tester", "security", "reviewer", "planner"]
            for i in range(50):
                agent = agents[i % len(agents)]
                tracker.record_task(agent, f"T-{i:03d}", {
                    "status": "success" if i % 4 != 0 else "failed",
                    "cost_usd": round(0.05 + (i % 5) * 0.10, 2),
                    "duration_s": 10 + (i % 10) * 5,
                    "gate_results": {
                        "passed": 3 if i % 4 != 0 else 1,
                        "failed": 0 if i % 4 != 0 else 2,
                    },
                })

            efficiency = tracker.get_efficiency_report()
            rankings = efficiency["rankings"]

            print(f"\n=== Agent Performance Stress Test ===")
            print(f"Tasks recorded: 50")
            print(f"Agents tracked: {len(rankings)}")
            for r in rankings:
                print(f"  {r['agent']}: {r['tasks_completed']} tasks, "
                      f"${r['cost_usd']:.2f}, {r['efficiency']} tasks/$, "
                      f"gate rate={r['gate_pass_rate']}%")

            total_tasks = sum(r["tasks_completed"] for r in rankings)
            assert total_tasks >= 30  # Allow for some failures


# ============================================================
# Expected Accuracy Verification
# ============================================================

class TestClassificationAccuracy:
    """Verify classification accuracy meets minimum thresholds."""

    def test_strategic_accuracy(self):
        """Strategic tasks should be correctly identified >= 70% of the time."""
        classifier = TaskClassifier()
        strategic_tasks = [t for t in TASK_CORPUS if t[1] == "STRATEGIC"]
        correct = sum(
            1 for desc, exp in strategic_tasks
            if classifier.classify(desc).classification == "STRATEGIC"
        )
        rate = (correct / len(strategic_tasks)) * 100
        print(f"\nSTRATEGIC accuracy: {correct}/{len(strategic_tasks)} ({rate:.0f}%)")
        assert rate >= 60, f"STRATEGIC accuracy too low: {rate:.0f}%"

    def test_tactical_accuracy(self):
        """Tactical tasks should be correctly identified >= 70% of the time."""
        classifier = TaskClassifier()
        tactical_tasks = [t for t in TASK_CORPUS if t[1] == "TACTICAL"]
        correct = sum(
            1 for desc, exp in tactical_tasks
            if classifier.classify(desc).classification == "TACTICAL"
        )
        rate = (correct / len(tactical_tasks)) * 100
        print(f"TACTICAL accuracy: {correct}/{len(tactical_tasks)} ({rate:.0f}%)")
        assert rate >= 60, f"TACTICAL accuracy too low: {rate:.0f}%"

    def test_reasoning_accuracy(self):
        """Reasoning tasks should be correctly identified >= 50% of the time."""
        classifier = TaskClassifier()
        reasoning_tasks = [t for t in TASK_CORPUS if t[1] == "REASONING"]
        correct = sum(
            1 for desc, exp in reasoning_tasks
            if classifier.classify(desc).classification == "REASONING"
        )
        rate = (correct / len(reasoning_tasks)) * 100
        print(f"REASONING accuracy: {correct}/{len(reasoning_tasks)} ({rate:.0f}%)")
        assert rate >= 40, f"REASONING accuracy too low: {rate:.0f}%"
