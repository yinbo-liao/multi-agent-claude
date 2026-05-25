#!/usr/bin/env python3
# multi_agent_orchestrator.py
# Production orchestrator for Claude Code multi-agent system.

import json
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed

# Ensure project root is on sys.path so orchestrator.lib imports work
# both when run as a module (-m orchestrator.orchestrator) and as a script
_project_root = Path(__file__).resolve().parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from orchestrator.lib.security_hooks import SecurityHook
from orchestrator.lib.cost_tracker import CostTracker as LibCostTracker

# --- Configuration ---

AGENT_CONFIGS = {
    "planner": {"model": "claude-haiku-3-5", "max_turns": 15, "cost_cap": 0.50},
    "coder": {"model": "claude-sonnet-4-6", "max_turns": 25, "cost_cap": 2.00},
    "tester": {"model": "claude-sonnet-4-6", "max_turns": 20, "cost_cap": 1.00},
    "security": {"model": "claude-sonnet-4-6", "max_turns": 10, "cost_cap": 0.50},
    "reviewer": {"model": "claude-opus-4-6", "max_turns": 15, "cost_cap": 3.00},
    "evaluator": {"model": "claude-opus-4-6", "max_turns": 10, "cost_cap": 2.00},
    "improver": {"model": "claude-sonnet-4-6", "max_turns": 15, "cost_cap": 1.00},
}

# Model pricing per 1K tokens (input, output)
MODEL_PRICING = {
    "claude-haiku-3-5": (0.0008, 0.004),
    "claude-sonnet-4-6": (0.003, 0.015),
    "claude-opus-4-6": (0.015, 0.075),
}

# --- Data Classes ---

@dataclass
class Task:
    id: str
    agent: str
    description: str
    dependencies: List[str] = field(default_factory=list)
    acceptance: str = ""
    status: str = "pending"
    result: Optional[str] = None
    cost: float = 0.0
    retries: int = 0


@dataclass
class ExecutionLog:
    timestamp: str
    agent: str
    task_id: str
    action: str
    tokens_used: int = 0
    cost: float = 0.0
    status: str = ""




# --- Cost Tracker ---

class CostTracker:
    def __init__(self):
        self.agent_costs: Dict[str, float] = {}
        self.total_cost = 0.0
        self.logs: List[ExecutionLog] = []

    def record(self, agent: str, task_id: str, tokens: int, cost: float):
        self.agent_costs[agent] = self.agent_costs.get(agent, 0.0) + cost
        self.total_cost += cost
        self.logs.append(ExecutionLog(
            timestamp=datetime.now().isoformat(),
            agent=agent,
            task_id=task_id,
            action="execute",
            tokens_used=tokens,
            cost=cost,
            status="completed"
        ))

    def check_budget(self, agent: str) -> bool:
        cap = AGENT_CONFIGS[agent]["cost_cap"]
        return self.agent_costs.get(agent, 0.0) < cap

    def report(self) -> str:
        lines = ["=== Cost Report ==="]
        for agent, cost in self.agent_costs.items():
            cap = AGENT_CONFIGS[agent]["cost_cap"]
            pct = (cost / cap) * 100
            lines.append(f"  {agent}: ${cost:.2f} / ${cap:.2f} ({pct:.0f}%)")
        lines.append(f"  TOTAL: ${self.total_cost:.2f}")
        return "\n".join(lines)


# --- Agent Runner ---

class AgentRunner:
    def __init__(self, cost_tracker: CostTracker, security: SecurityHook):
        self.cost_tracker = cost_tracker
        self.security = security
        self.project_root = Path.cwd()

    def _estimate_cost(self, model: str, prompt_chars: int, output_chars: int) -> float:
        """Estimate cost from token counts using model pricing (4 chars ≈ 1 token)."""
        pricing = MODEL_PRICING.get(model, (0.003, 0.015))
        input_tokens = prompt_chars / 4
        output_tokens = output_chars / 4
        return (input_tokens / 1000) * pricing[0] + (output_tokens / 1000) * pricing[1]

    def run_agent(self, agent_name: str, task: Task, prompt: str) -> Dict:
        config = AGENT_CONFIGS[agent_name]
        if not self.cost_tracker.check_budget(agent_name):
            return {"status": "blocked", "reason": "Budget exceeded", "output": None}

        # Scan the prompt for dangerous patterns before execution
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
                cmd, capture_output=True, text=True, timeout=1800, cwd=self.project_root
            )
            elapsed = time.time() - start_time
            cost = self._estimate_cost(
                config["model"], len(prompt), len(result.stdout or "")
            )
            self.cost_tracker.record(agent_name, task.id, 0, cost)
            return {
                "status": "success" if result.returncode == 0 else "failed",
                "output": result.stdout,
                "stderr": result.stderr,
                "elapsed": elapsed,
                "cost": cost
            }
        except subprocess.TimeoutExpired:
            return {"status": "timeout", "reason": "Agent exceeded 1800s limit", "output": None}
        except Exception as e:
            return {"status": "error", "reason": str(e), "output": None}


# --- Main Orchestrator ---

class MultiAgentOrchestrator:
    def __init__(self):
        self.cost_tracker = CostTracker()
        self.security = SecurityHook()
        self.runner = AgentRunner(self.cost_tracker, self.security)
        self.tasks: Dict[str, Task] = {}
        self.max_retries = 3

    def _extract_json(self, text: str) -> str:
        """Extract JSON from agent output that may contain markdown fences."""
        if not text:
            return ""
        import re
        m = re.search(r'\{[\s\S]*\}', text)
        return m.group(0) if m else text

    def plan(self, goal: str) -> List[Task]:
        prompt = f"Goal: {goal}\n\nDecompose into tasks and return JSON."
        result = self.runner.run_agent("planner", Task("plan", "planner", "Plan goal"), prompt)
        if result["status"] != "success":
            raise RuntimeError(f"Planning failed: {result.get('reason', result.get('stderr', 'unknown'))}")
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
            tasks.append(Task(
                id=t["id"],
                agent=t["agent"],
                description=t.get("description", ""),
                dependencies=t.get("dependencies", []),
                acceptance=t.get("acceptance", ""),
            ))
        if not tasks:
            raise RuntimeError("Planner produced zero valid tasks")
        return tasks

    def execute_parallel(self, tasks: List[Task]) -> None:
        completed = set()
        while len(completed) < len(tasks):
            ready = [t for t in tasks
                     if t.id not in completed
                     and all(d in completed for d in t.dependencies)
                     and t.status == "pending"]
            if not ready and len(completed) < len(tasks):
                stuck = [t for t in tasks if t.id not in completed and t.status == "running"]
                if stuck:
                    raise RuntimeError(
                        f"Deadlock: {len(stuck)} tasks stuck in 'running' state: "
                        f"{[t.id for t in stuck]}"
                    )
                raise RuntimeError("Deadlock detected — circular dependencies?")
            with ThreadPoolExecutor(max_workers=5) as executor:
                futures = {}
                for task in ready:
                    task.status = "running"
                    prompt = f"Task: {task.description}\nAcceptance: {task.acceptance}"
                    future = executor.submit(self.runner.run_agent, task.agent, task, prompt)
                    futures[future] = task
                for future in as_completed(futures):
                    task = futures[future]
                    result = future.result()
                    if result["status"] == "success":
                        task.status = "completed"
                        task.result = result["output"]
                        completed.add(task.id)
                    else:
                        task.status = "failed"
                        task.retries += 1
                        if task.retries >= self.max_retries:
                            raise RuntimeError(f"Task {task.id} failed after {self.max_retries} retries")
                        task.status = "pending"

    def evaluate(self, goal: str, tasks: List[Task]) -> Dict:
        prompt = f"Goal: {goal}\nTasks: {[t.__dict__ for t in tasks]}\nValidate all acceptance criteria."
        return self.runner.run_agent("evaluator", Task("eval", "evaluator", "Evaluate"), prompt)

    def improve(self, tasks: List[Task]) -> None:
        prompt = f"Analyze execution and suggest improvements.\nTasks: {[t.__dict__ for t in tasks]}"
        self.runner.run_agent("improver", Task("improve", "improver", "Improve"), prompt)

    def run(self, goal: str, max_retries: int = 2) -> Dict:
        print(f"Goal: {goal}")
        print("Planning...")
        tasks = self.plan(goal)
        for t in tasks:
            self.tasks[t.id] = t
        print(f"   Created {len(tasks)} tasks")
        for attempt in range(max_retries + 1):
            print(f"Execution (attempt {attempt + 1}/{max_retries + 1})...")
            try:
                self.execute_parallel(tasks)
            except RuntimeError as e:
                print(f"   Execution failed: {e}")
                if attempt == max_retries:
                    return {"status": "failed", "reason": str(e)}
                continue
            print("Evaluating...")
            eval_result = self.evaluate(goal, tasks)
            if eval_result["status"] == "success":
                print("Goal achieved!")
                self.improve(tasks)
                print(self.cost_tracker.report())
                return {"status": "success", "tasks": tasks, "cost": self.cost_tracker.total_cost}
            else:
                print(f"   Evaluation failed: {eval_result.get('output', 'Unknown')}")
                if attempt == max_retries:
                    return {"status": "failed", "reason": "Evaluation failed after max retries"}
                goal = f"{goal}\n\nPrevious attempt failed. Fix: {eval_result.get('output', '')}"
                tasks = self.plan(goal)
        return {"status": "failed", "reason": "Max retries exceeded"}


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Multi-Agent Claude Orchestrator")
    parser.add_argument("--goal", required=True, help="The goal to achieve")
    parser.add_argument("--max-retries", type=int, default=2, help="Max retry cycles")
    parser.add_argument("--dry-run", action="store_true", help="Plan only, don't execute")
    args = parser.parse_args()
    orchestrator = MultiAgentOrchestrator()
    if args.dry_run:
        tasks = orchestrator.plan(args.goal)
        print(json.dumps([t.__dict__ for t in tasks], indent=2))
        return
    result = orchestrator.run(args.goal, args.max_retries)
    print(json.dumps({
        "status": result["status"],
        "cost": result.get("cost", 0),
        "task_count": len(result.get("tasks", []))
    }, indent=2))


if __name__ == "__main__":
    main()
