#!/usr/bin/env python3
"""Hybrid Multi-Agent Orchestrator with Claude + Reasonix (DeepSeek) support.

Routes tasks intelligently between Anthropic Claude (STRATEGIC) and
DeepSeek via Reasonix (TACTICAL) for 60-85% cost reduction while
maintaining Claude-level quality on critical decisions.
"""

import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed

import yaml

# Ensure project root is on sys.path
_project_root = Path(__file__).resolve().parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from orchestrator.lib.security_hooks import SecurityHook
from orchestrator.lib.cost_tracker import CostTracker as LibCostTracker, CostEntry
from orchestrator.lib.task_classifier import TaskClassifier, ClassificationResult
from orchestrator.lib.reasonix_runner import ReasonixRunner, ReasonixResult
from orchestrator.lib.gate_runner import GateRunner, GateReport
from orchestrator.lib.spec_to_tasks import SpecToTasks
from orchestrator.lib.gate_history import GateHistoryAnalyzer
from orchestrator.lib.agent_performance import AgentPerformanceTracker
from orchestrator.lib.auto_improver import AutoImprover

# --- Configuration ---

AGENT_CONFIGS = {
    "planner": {"model": "claude-haiku-3-5", "max_turns": 15, "cost_cap": 0.50},
    "coder": {"model": "claude-sonnet-4-6", "max_turns": 25, "cost_cap": 2.00},
    "tester": {"model": "claude-sonnet-4-6", "max_turns": 20, "cost_cap": 1.00},
    "security": {"model": "claude-sonnet-4-6", "max_turns": 10, "cost_cap": 0.50},
    "reviewer": {"model": "claude-opus-4-6", "max_turns": 15, "cost_cap": 3.00},
    "evaluator": {"model": "claude-opus-4-6", "max_turns": 10, "cost_cap": 2.00},
    "improver": {"model": "claude-sonnet-4-6", "max_turns": 15, "cost_cap": 1.00},
    "reasonix-executor": {"model": "deepseek-v4-flash", "max_turns": 20, "cost_cap": 1.00},
}

MODEL_PRICING = {
    "claude-haiku-3-5": (0.0008, 0.004),
    "claude-sonnet-4-6": (0.003, 0.015),
    "claude-opus-4-6": (0.015, 0.075),
    "deepseek-v4-flash": (0.00014, 0.00028),
}

# Always-strategic agents — these never route to Reasonix
STRATEGIC_ONLY_AGENTS = frozenset({
    "security", "security-auditor",
    "reviewer", "evaluator", "governor", "improver",
})

# Agents that can produce REASONING-classified tasks (spec generation, architecture)
REASONING_CAPABLE_AGENTS = frozenset({
    "planner", "api-design",
})


# --- Data Classes ---

@dataclass
class Task:
    id: str
    agent: str
    description: str
    dependencies: List[str] = field(default_factory=list)
    acceptance: str = ""
    target_files: List[str] = field(default_factory=list)
    status: str = "pending"
    result: Optional[str] = None
    cost: float = 0.0
    retries: int = 0
    classification: str = ""  # "STRATEGIC" | "TACTICAL"
    provider: str = ""        # "anthropic" | "deepseek"
    fallback_used: bool = False


@dataclass
class ExecutionLog:
    timestamp: str
    agent: str
    task_id: str
    action: str
    tokens_used: int = 0
    cost: float = 0.0
    status: str = ""
    provider: str = "anthropic"


# --- Agent Runner ---

class AgentRunner:
    """Runs Claude agents via subprocess."""

    def __init__(self, cost_tracker: LibCostTracker, security: SecurityHook):
        self.cost_tracker = cost_tracker
        self.security = security
        self.project_root = Path.cwd()

    def _estimate_cost(self, model: str, prompt_chars: int, output_chars: int) -> float:
        pricing = MODEL_PRICING.get(model, (0.003, 0.015))
        input_tokens = prompt_chars / 4
        output_tokens = output_chars / 4
        return (input_tokens / 1000) * pricing[0] + (output_tokens / 1000) * pricing[1]

    def run_agent(self, agent_name: str, task: Task, prompt: str) -> Dict:
        config = AGENT_CONFIGS[agent_name]

        if self.cost_tracker.is_over_budget(agent_name):
            return {"status": "blocked", "reason": "Budget exceeded", "output": None}

        safe, reason = self.security.scan_command(prompt)
        if not safe:
            return {"status": "blocked", "reason": reason, "output": None}

        agent_file = self.project_root / ".claude" / "agents" / f"{agent_name}.agent.yaml"
        cmd = [
            "claude", "--agent", str(agent_file),
            "--model", config["model"],
            "--max-turns", str(config["max_turns"]),
            "--prompt", prompt
        ]

        start_time = time.time()
        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=1800,
                cwd=self.project_root
            )
            elapsed = time.time() - start_time
            cost = self._estimate_cost(
                config["model"], len(prompt), len(result.stdout or "")
            )
            self.cost_tracker.record(
                agent=agent_name, task_id=task.id, tokens=0,
                cost=cost, provider="anthropic", model=config["model"],
            )
            return {
                "status": "success" if result.returncode == 0 else "failed",
                "output": result.stdout,
                "stderr": result.stderr,
                "elapsed": elapsed,
                "cost": cost,
            }
        except subprocess.TimeoutExpired:
            return {"status": "timeout", "reason": "Agent exceeded 1800s limit", "output": None}
        except Exception as e:
            return {"status": "error", "reason": str(e), "output": None}


# --- Main Orchestrator ---

class MultiAgentOrchestrator:
    """Hybrid orchestrator with Claude + Reasonix support."""

    def __init__(self, use_reasonix: bool = True, reasonix_mock: Optional[bool] = None):
        self.cost_tracker = LibCostTracker(session_budget=25.00)
        self.security = SecurityHook()
        self.runner = AgentRunner(self.cost_tracker, self.security)
        self.classifier = TaskClassifier()
        self.use_reasonix = use_reasonix
        self.tasks: Dict[str, Task] = {}
        self.max_retries = 3

        if use_reasonix:
            self.reasonix = ReasonixRunner(
                cost_tracker=self.cost_tracker,
                security_hook=self.security,
                default_preset="flash",
                budget_cap=2.00,
                mock_mode=reasonix_mock,
            )
        else:
            self.reasonix = None

    def _extract_json(self, text: str) -> str:
        if not text:
            return ""
        import re
        m = re.search(r'\{[\s\S]*\}', text)
        return m.group(0) if m else text

    def plan(self, goal: str) -> List[Task]:
        prompt = f"Goal: {goal}\n\nDecompose into tasks and return JSON with 'tasks' array."
        result = self.runner.run_agent(
            "planner", Task("plan", "planner", "Plan goal"), prompt
        )
        if result["status"] != "success":
            raise RuntimeError(
                f"Planning failed: {result.get('reason', result.get('stderr', 'unknown'))}"
            )

        output = result.get("output") or ""
        try:
            plan_data = json.loads(self._extract_json(output))
        except (json.JSONDecodeError, ValueError) as e:
            raise RuntimeError(f"Planner returned invalid JSON: {e}")

        if not isinstance(plan_data, dict) or "tasks" not in plan_data:
            raise RuntimeError("Planner output missing 'tasks' key")

        tasks = []
        for t in plan_data["tasks"]:
            if not isinstance(t, dict):
                continue
            if "id" not in t or "agent" not in t:
                continue
            task = Task(
                id=t["id"],
                agent=t["agent"],
                description=t.get("description", ""),
                dependencies=t.get("dependencies", []),
                acceptance=t.get("acceptance", ""),
                target_files=t.get("target_files", t.get("files", [])),
            )
            # Classify task for routing
            classification = self._classify_task(task)
            task.classification = classification.classification
            task.provider = classification.recommended_provider
            tasks.append(task)

        if not tasks:
            raise RuntimeError("Planner produced zero valid tasks")
        return tasks

    def _classify_task(self, task: Task) -> ClassificationResult:
        """Classify a task and determine routing.

        Returns ClassificationResult with STRATEGIC/TACTICAL/REASONING.
        REASONING tasks route to reasoning models for spec/architecture work.
        """
        # Always-strategic agents bypass classification
        if task.agent in STRATEGIC_ONLY_AGENTS:
            return ClassificationResult(
                classification="STRATEGIC", confidence=1.0,
                reasons=[f"Agent '{task.agent}' is always STRATEGIC"],
                recommended_provider="anthropic",
                recommended_model="claude-opus-4-6",
            )
        # Reasoning-capable agents may produce REASONING-classified tasks
        if task.agent in REASONING_CAPABLE_AGENTS:
            result = self.classifier.classify(
                task.description, task.target_files, task.agent
            )
            # Confirm planner tasks with design content route appropriately
            if task.agent == "planner" and result.classification == "STRATEGIC":
                desc_lower = task.description.lower()
                design_signals = ("spec", "design", "architecture", "plan",
                                "analysis", "evaluate", "recommend")
                if any(kw in desc_lower for kw in design_signals):
                    return ClassificationResult(
                        classification="REASONING", confidence=0.75,
                        reasons=["Planner agent with spec/design work"],
                        recommended_provider="resonix",
                        recommended_model="resonix-reasoner-v2",
                    )
            return result
        # Use the classifier for hybrid agents (coder, tester, etc.)
        return self.classifier.classify(
            task.description, task.target_files, task.agent
        )

    def execute_parallel(self, tasks: List[Task]) -> None:
        """Execute tasks with intelligent provider routing."""
        completed: set = set()

        while len(completed) < len(tasks):
            ready = [t for t in tasks
                     if t.id not in completed
                     and all(d in completed for d in t.dependencies)
                     and t.status == "pending"]

            if not ready and len(completed) < len(tasks):
                stuck = [t for t in tasks
                         if t.id not in completed and t.status == "running"]
                if stuck:
                    raise RuntimeError(
                        f"Deadlock: {len(stuck)} tasks stuck in 'running': "
                        f"{[t.id for t in stuck]}"
                    )
                raise RuntimeError("Deadlock — circular dependencies?")

            with ThreadPoolExecutor(max_workers=5) as executor:
                futures = {}
                for task in ready:
                    task.status = "running"
                    future = executor.submit(self._execute_task, task)
                    futures[future] = task

                for future in as_completed(futures):
                    task = futures[future]
                    result = future.result()

                    if result["status"] == "success":
                        task.status = "completed"
                        task.result = result.get("output", "")
                        task.cost = result.get("cost", 0.0)
                        completed.add(task.id)
                    elif result["status"] == "fallback":
                        # Reasonix failed, retry with Claude
                        task.fallback_used = True
                        task.provider = "anthropic"
                        task.status = "pending"
                    else:
                        task.status = "failed"
                        task.retries += 1
                        if task.retries >= self.max_retries:
                            raise RuntimeError(
                                f"Task {task.id} failed after {self.max_retries} retries"
                            )
                        task.status = "pending"

    def _execute_task(self, task: Task) -> Dict:
        """Execute a single task via the appropriate provider.

        Routing:
        - STRATEGIC → Claude (anthropic)
        - TACTICAL  → Reasonix/DeepSeek (falls back to Claude)
        - REASONING → Claude with specialized reasoning prompt (or Resonix when available)
        """
        if task.provider == "deepseek" and self.reasonix is not None:
            return self._execute_reasonix(task)
        elif task.classification == "REASONING":
            return self._execute_reasoning(task)
        else:
            return self._execute_claude(task)

    def _execute_reasonix(self, task: Task) -> Dict:
        """Execute via Reasonix with fallback to Claude."""
        rx_result = self.reasonix.execute(
            task_id=task.id,
            task_description=task.description,
            cwd=str(_project_root),
            preset="flash",
            budget=2.00,
            target_files=task.target_files,
        )

        if rx_result.success and not rx_result.fallback_to_claude:
            task.provider = "deepseek"
            return {
                "status": "success",
                "output": rx_result.output or "",
                "cost": rx_result.cost_usd,
                "provider": "deepseek",
                "cache_hit": rx_result.cache_hit_tokens,
            }

        # Fallback to Claude
        return {
            "status": "fallback",
            "reason": rx_result.error_message or "Reasonix execution failed",
            "cost": rx_result.cost_usd,
        }

    def _execute_claude(self, task: Task) -> Dict:
        """Execute via Claude agent."""
        prompt = f"Task: {task.description}\nAcceptance: {task.acceptance}"
        if task.target_files:
            prompt += f"\nTarget files: {', '.join(task.target_files)}"

        result = self.runner.run_agent(task.agent, task, prompt)
        task.provider = "anthropic"
        return result

    def _execute_reasoning(self, task: Task) -> Dict:
        """Execute a REASONING-classified task.

        Currently routes to Claude with a reasoning-oriented prompt.
        When Resonix/Reasonix reasoning API is available, this will
        route to the reasoning model instead.
        """
        # Build a reasoning-oriented prompt
        prompt = (
            f"REASONING TASK — Provide thorough analysis and structured output.\n\n"
            f"Task: {task.description}\n"
            f"Acceptance Criteria: {task.acceptance}\n\n"
            f"Instructions:\n"
            f"1. Think step by step through the problem\n"
            f"2. Consider trade-offs and alternatives\n"
            f"3. Output structured, well-reasoned results\n"
            f"4. Include specific measurements and targets where applicable\n"
        )
        result = self.runner.run_agent(
            "planner", task, prompt  # Use planner agent for reasoning tasks
        )
        task.provider = "anthropic"  # TODO: route to Resonix when available
        return result

    def plan_from_spec(self, spec_path: str) -> List[Task]:
        """Generate a task list from an OpenSpec YAML specification.

        Uses the SpecToTasks generator to extract structured tasks
        with auto-classification and dependency ordering.

        Args:
            spec_path: Path to an OpenSpec YAML file.

        Returns:
            List of Task objects ready for execution.
        """
        generator = SpecToTasks(classifier=self.classifier)

        try:
            task_dicts = generator.generate_from_spec(spec_path)
        except FileNotFoundError:
            raise RuntimeError(f"Spec file not found: {spec_path}")
        except yaml.YAMLError as e:
            raise RuntimeError(f"Invalid YAML in spec: {e}")

        if not task_dicts:
            raise RuntimeError(f"No tasks extracted from spec: {spec_path}")

        tasks = []
        for td in task_dicts:
            task = Task(
                id=td["id"],
                agent=td["agent"],
                description=td["description"],
                dependencies=td.get("dependencies", []),
                acceptance=td.get("acceptance", ""),
                target_files=td.get("target_files", []),
                classification=td.get("classification", ""),
                provider=td.get("provider", ""),
            )
            tasks.append(task)
            self.tasks[task.id] = task

        summary = generator.get_task_summary(task_dicts)
        strategic = summary["by_classification"].get("STRATEGIC", 0)
        tactical = summary["by_classification"].get("TACTICAL", 0)
        reasoning = summary["by_classification"].get("REASONING", 0)
        print(
            f"   Generated {len(tasks)} tasks from spec: "
            f"{strategic} STRATEGIC, {tactical} TACTICAL, "
            f"{reasoning} REASONING "
            f"(avg complexity: {summary['avg_complexity']})"
        )

        return tasks

    def evaluate(self, goal: str, tasks: List[Task]) -> Dict:
        prompt = (
            f"Goal: {goal}\n"
            f"Tasks: {[t.__dict__ for t in tasks]}\n"
            f"Validate all acceptance criteria."
        )
        return self.runner.run_agent(
            "evaluator", Task("eval", "evaluator", "Evaluate"), prompt
        )

    def run_gates(self, target: str = "all", fail_fast: bool = False) -> GateReport:
        """Run all configured quality gates.

        Args:
            target: Target layer (backend, frontend, all).
            fail_fast: If True, stop on first gate failure.

        Returns:
            GateReport with full results, summary, and recommendations.
        """
        print("Running quality gates...")
        runner = GateRunner()
        report = runner.run_all(target=target, fail_fast=fail_fast)

        if report.all_passed:
            print(f"   All {report.summary['total']} gates passed ({report.pass_rate:.0f}%)")
        else:
            print(f"   {report.summary['failed']} gates failed, "
                  f"{report.summary['passed']} passed, "
                  f"{report.summary['errors']} errors")
            for rec in report.recommendations:
                print(f"   [{rec['gate_id']}] {rec['name']}: {rec['suggestion'][:80]}")

        return report

    def improve(self, tasks: List[Task]) -> Dict:
        """Run the improver agent and return the hybrid cost report.

        Also runs the memory/feedback cycle: analyzes gate history,
        tracks agent performance, and suggests auto-improvements.
        """
        hybrid_report = self.cost_tracker.get_hybrid_report()
        memory_insights = self._run_memory_cycle(tasks, hybrid_report)

        prompt = (
            f"Analyze execution and suggest improvements.\n"
            f"Tasks: {[t.__dict__ for t in tasks]}\n"
            f"Cost Report: {json.dumps(hybrid_report, indent=2)}\n"
            f"Memory Insights: {json.dumps(memory_insights, indent=2)}\n"
            f"Focus on: classification accuracy, fallback reduction, "
            f"STRATEGIC/TACTICAL/REASONING routing optimization."
        )
        result = self.runner.run_agent(
            "improver", Task("improve", "improver", "Improve"), prompt
        )
        result["hybrid_report"] = hybrid_report
        result["memory_insights"] = memory_insights
        return result

    def _run_memory_cycle(
        self, tasks: List[Task], hybrid_report: Dict
    ) -> Dict[str, Any]:
        """Run the memory/feedback cycle after execution.

        Analyzes gate history patterns, tracks agent performance,
        and triggers auto-improvements when applicable.

        Args:
            tasks: Completed task list.
            hybrid_report: Cost report from the session.

        Returns:
            Dict with pattern insights, performance updates, and suggestions.
        """
        # 1. Analyze gate history for patterns
        gate_analyzer = GateHistoryAnalyzer()
        health = gate_analyzer.get_health_report()

        # 2. Track agent performance
        perf_tracker = AgentPerformanceTracker()
        for task in tasks:
            perf_tracker.record_task(
                agent_name=task.agent,
                task_id=task.id,
                result={
                    "status": task.status,
                    "cost_usd": task.cost,
                    "duration_s": 0.0,
                    "gate_results": {"passed": 0, "failed": 0},
                },
            )
        perf_tracker.save()
        efficiency = perf_tracker.get_efficiency_report()

        # 3. Run auto-improver
        improver = AutoImprover()
        analysis = improver.analyze()
        auto_results = improver.apply_all_auto()

        # 4. Collect insights
        patterns = health.get("patterns", [])
        recommendations = health.get("recommendations", [])

        if patterns:
            print(f"\n=== Memory Feedback ===")
            print(f"   Gate Health: {health['overview']['pass_rate']}% pass rate "
                  f"({health['overview']['trend']})")
            print(f"   Patterns detected: {len(patterns)}")
            for p in patterns[:3]:
                print(f"   [{p['gate_id']}] {p['gate_name']}: {p['frequency']}x failures")
            auto_count = sum(1 for r in auto_results if r.get("status") == "applied")
            if auto_count:
                print(f"   Auto-improvements applied: {auto_count}")
            if recommendations:
                print(f"   Top recommendation: {recommendations[0]['description'][:80]}...")

        return {
            "gate_health": {
                "pass_rate": health["overview"]["pass_rate"],
                "trend": health["overview"]["trend"],
                "patterns": patterns,
            },
            "agent_efficiency": {
                "total_cost": efficiency["overview"]["total_cost_usd"],
                "avg_efficiency": efficiency["overview"]["avg_efficiency"],
                "degrading_agents": len(efficiency.get("degrading_agents", [])),
            },
            "improvements": {
                "suggested": analysis["actions_available"],
                "auto_applied": sum(1 for r in auto_results if r.get("status") == "applied"),
                "log": improver.get_improvement_log(limit=5),
            },
        }

    def run(self, goal: str, max_retries: int = 2) -> Dict:
        print(f"Goal: {goal}")
        print("Planning...")
        tasks = self.plan(goal)
        for t in tasks:
            self.tasks[t.id] = t

        strategic = sum(1 for t in tasks if t.classification == "STRATEGIC")
        tactical = sum(1 for t in tasks if t.classification == "TACTICAL")
        print(f"   Created {len(tasks)} tasks ({strategic} STRATEGIC, {tactical} TACTICAL)")

        for attempt in range(max_retries + 1):
            print(f"Execution (attempt {attempt + 1}/{max_retries + 1})...")
            try:
                self.execute_parallel(tasks)
            except RuntimeError as e:
                print(f"   Execution failed: {e}")
                if attempt == max_retries:
                    return {"status": "failed", "reason": str(e)}
                continue

            # Run quality gates after execution
            gate_report = self.run_gates(target="all", fail_fast=False)

            print("Evaluating...")
            eval_result = self.evaluate(goal, tasks)
            if eval_result["status"] == "success":
                print("Goal achieved!")
                improve_result = self.improve(tasks)
                print(self.cost_tracker.report())

                hybrid_report = improve_result.get("hybrid_report", {})
                if hybrid_report:
                    print(f"\n=== Hybrid Savings ===")
                    print(f"  Actual cost:    ${hybrid_report['total_cost_usd']:.2f}")
                    print(f"  Pure Claude:    ${hybrid_report['pure_claude_projected_usd']:.2f}")
                    print(f"  Savings:        {hybrid_report['savings_percent']}%")

                # Also show Reasonix stats if available
                if self.reasonix:
                    rx_stats = self.reasonix.get_stats()
                    if rx_stats["tasks_executed"] > 0:
                        print(f"  Reasonix tasks: {rx_stats['tasks_executed']}")
                        print(f"  Cache hit rate: {rx_stats['cache_hit_rate']}%")
                        print(f"  Mode:           {rx_stats['mode']}")

                return {
                    "status": "success",
                    "tasks": [t.__dict__ for t in tasks],
                    "cost": self.cost_tracker.total_cost,
                    "hybrid_report": hybrid_report,
                    "gate_report": {
                        "all_passed": gate_report.all_passed,
                        "summary": gate_report.summary,
                        "recommendations": gate_report.recommendations,
                    },
                }
            else:
                print(f"   Evaluation failed: {eval_result.get('output', 'Unknown')}")
                if attempt == max_retries:
                    return {"status": "failed", "reason": "Evaluation failed after max retries"}
                goal = f"{goal}\n\nPrevious attempt failed. Fix: {eval_result.get('output', '')}"
                tasks = self.plan(goal)

        return {"status": "failed", "reason": "Max retries exceeded"}


def main():
    import argparse
    parser = argparse.ArgumentParser(
        description="Hybrid Multi-Agent Orchestrator (Claude + Reasonix/DeepSeek)"
    )
    parser.add_argument("--goal", required=True, help="The goal to achieve")
    parser.add_argument("--max-retries", type=int, default=2, help="Max retry cycles")
    parser.add_argument("--dry-run", action="store_true", help="Plan only, don't execute")
    parser.add_argument("--no-reasonix", action="store_true",
                        help="Disable Reasonix, use Claude-only execution")
    parser.add_argument("--reasonix-mock", choices=["on", "off", "auto"],
                        default="auto", help="Reasonix mock mode (default: auto)")
    args = parser.parse_args()

    mock_mode = None if args.reasonix_mock == "auto" else (args.reasonix_mock == "on")

    orchestrator = MultiAgentOrchestrator(
        use_reasonix=not args.no_reasonix,
        reasonix_mock=mock_mode,
    )

    if args.dry_run:
        tasks = orchestrator.plan(args.goal)
        print(json.dumps([t.__dict__ for t in tasks], indent=2))
        return

    result = orchestrator.run(args.goal, args.max_retries)
    print(json.dumps({
        "status": result["status"],
        "cost": result.get("cost", 0),
        "task_count": len(result.get("tasks", [])),
    }, indent=2))


if __name__ == "__main__":
    main()
