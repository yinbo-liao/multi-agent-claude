"""Reasonix runner with cost tracking, health checks, and fallback logic.

Supports both real Reasonix CLI execution and a simulated mock mode
for testing and development. When Reasonix is unavailable, the mock
mode provides realistic behavior for integration testing.
"""

import json
import os
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .cost_tracker import CostTracker, CostEntry
from .security_hooks import SecurityHook


@dataclass
class ReasonixResult:
    success: bool
    task_id: str
    files_modified: List[str] = field(default_factory=list)
    cost_usd: float = 0.0
    cache_hit_tokens: int = 0
    cache_miss_tokens: int = 0
    reviewer_score: Optional[float] = None
    fallback_to_claude: bool = False
    error_message: Optional[str] = None
    output: Optional[str] = None
    elapsed_ms: float = 0.0


class ReasonixRunner:
    """Manages Reasonix headless execution with full telemetry.

    When REASONIX_MOCK_MODE env var is set or the reasonix CLI is not
    found, operates in simulated mode for testing and development.
    """

    def __init__(
        self,
        cost_tracker: CostTracker,
        security_hook: SecurityHook,
        default_preset: str = "flash",
        budget_cap: float = 2.00,
        mock_mode: Optional[bool] = None,
    ):
        self.cost_tracker = cost_tracker
        self.security_hook = security_hook
        self.default_preset = default_preset
        self.budget_cap = budget_cap
        self._health_check_passed = False

        # Auto-detect mock mode: use mock if CLI not found or env var set
        if mock_mode is None:
            mock_env = os.environ.get("REASONIX_MOCK_MODE", "").lower()
            self._mock_mode = mock_env in ("1", "true", "yes") or not self._cli_found()
        else:
            self._mock_mode = mock_mode

    def _cli_found(self) -> bool:
        """Check if reasonix CLI is available."""
        try:
            result = subprocess.run(
                ["reasonix", "--version"],
                capture_output=True, text=True, timeout=10
            )
            return result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return False

    def health_check(self) -> bool:
        """Run reasonix doctor before any delegation."""
        if self._mock_mode:
            self._health_check_passed = True
            return True

        try:
            result = subprocess.run(
                ["reasonix", "doctor"],
                capture_output=True, text=True, timeout=30
            )
            self._health_check_passed = result.returncode == 0
            return self._health_check_passed
        except (subprocess.TimeoutExpired, FileNotFoundError):
            self._health_check_passed = False
            return False

    def execute(
        self,
        task_id: str,
        task_description: str,
        cwd: Optional[str] = None,
        preset: Optional[str] = None,
        budget: Optional[float] = None,
        target_files: Optional[List[str]] = None,
    ) -> ReasonixResult:
        """Execute task via Reasonix with full monitoring.

        Args:
            task_id: Unique task identifier.
            task_description: Detailed task description for the agent.
            cwd: Working directory. Defaults to current directory.
            preset: Reasonix preset (flash, pro). Default: flash.
            budget: Cost cap for this task. Default: self.budget_cap.
            target_files: Expected files to be modified (for security scan).

        Returns:
            ReasonixResult with execution details.
        """
        cwd = cwd or os.getcwd()
        preset = preset or self.default_preset
        budget = budget or self.budget_cap

        # Pre-flight: health check
        if not self._health_check_passed and not self.health_check():
            return ReasonixResult(
                success=False, task_id=task_id,
                fallback_to_claude=True,
                error_message="Reasonix health check failed",
            )

        # Security pre-scan: task description + target files
        blocked, reason = self.security_hook.scan_reasonix_task(
            task_description, target_files or []
        )
        if blocked:
            return ReasonixResult(
                success=False, task_id=task_id,
                fallback_to_claude=True,
                error_message=f"Security block: {reason}",
            )

        # Execute
        start_time = time.time()

        if self._mock_mode:
            result = self._execute_mock(task_id, task_description, cwd, preset, budget)
        else:
            result = self._execute_real(task_id, task_description, cwd, preset, budget)

        result.elapsed_ms = (time.time() - start_time) * 1000

        # Post-execution security scan on modified files
        if result.success and result.files_modified:
            issues = []
            for f in result.files_modified:
                filepath = os.path.join(cwd, f)
                if os.path.exists(filepath):
                    try:
                        with open(filepath, "r", encoding="utf-8") as fh:
                            content = fh.read()
                        file_issues = self.security_hook.scan_code(filepath, content)
                        issues.extend(file_issues)
                    except (OSError, UnicodeDecodeError):
                        pass

            if issues:
                return ReasonixResult(
                    success=False, task_id=task_id,
                    files_modified=result.files_modified,
                    cost_usd=result.cost_usd,
                    cache_hit_tokens=result.cache_hit_tokens,
                    cache_miss_tokens=result.cache_miss_tokens,
                    fallback_to_claude=True,
                    error_message=f"Post-execution security: {len(issues)} issue(s)",
                )

        # Log cost
        self.cost_tracker.record(
            agent=f"reasonix-{preset}",
            task_id=task_id,
            tokens=result.cache_hit_tokens + result.cache_miss_tokens,
            cost=result.cost_usd,
            provider="deepseek",
            cache_hit_tokens=result.cache_hit_tokens,
            cache_miss_tokens=result.cache_miss_tokens,
            model=f"deepseek-v4-{preset}",
        )

        return result

    def _execute_real(self, task_id: str, task_description: str,
                      cwd: str, preset: str, budget: float) -> ReasonixResult:
        """Execute via real Reasonix CLI."""
        cmd = [
            "reasonix", "run", task_description,
            "--no-session",
            "--preset", preset,
            "--budget", str(budget),
            "--cwd", cwd,
        ]

        try:
            proc = subprocess.run(
                cmd, cwd=cwd, capture_output=True, text=True, timeout=300
            )

            cost, cache_hit, cache_miss = self._parse_transcript()
            files_modified = self._get_modified_files(cwd)

            return ReasonixResult(
                success=proc.returncode == 0,
                task_id=task_id,
                files_modified=files_modified,
                cost_usd=cost,
                cache_hit_tokens=cache_hit,
                cache_miss_tokens=cache_miss,
                output=proc.stdout,
                error_message=proc.stderr if proc.returncode != 0 else None,
            )

        except subprocess.TimeoutExpired:
            return ReasonixResult(
                success=False, task_id=task_id,
                fallback_to_claude=True,
                error_message="Reasonix execution timeout (>5min)",
            )

    def _execute_mock(self, task_id: str, task_description: str,
                      cwd: str, preset: str, budget: float) -> ReasonixResult:
        """Simulate Reasonix execution for testing.

        Produces realistic cost/token metrics based on task complexity.
        In mock mode, creates a temp mock output file to simulate work
        rather than scanning real git-diff files (which may contain
        security patterns in the project source).
        """
        # Simulate processing delay (minimal)
        time.sleep(0.01)

        # Simulate cost based on task description length and preset
        desc_len = len(task_description)
        base_tokens = max(2000, desc_len * 6)  # ~6 tokens per char, min 2K

        if preset == "flash":
            # Flash: high cache hit rate, low cost
            cache_hit = int(base_tokens * 0.78)  # 78% cache hit
            cache_miss = base_tokens - cache_hit
            cost = (cache_hit / 1_000_000) * 0.0028 + (cache_miss / 1_000_000) * 0.14
        elif preset == "pro":
            # Pro: lower cache hit rate, higher cost
            cache_hit = int(base_tokens * 0.55)
            cache_miss = base_tokens - cache_hit
            cost = (cache_hit / 1_000_000) * 0.008 + (cache_miss / 1_000_000) * 0.42
        else:
            cache_hit = int(base_tokens * 0.65)
            cache_miss = base_tokens - cache_hit
            cost = (cache_hit / 1_000_000) * 0.005 + (cache_miss / 1_000_000) * 0.28

        cost = min(cost, budget)  # Cap at budget

        # In mock mode, create a simulated output file (avoid scanning
        # real project files that may contain security patterns in their source)
        mock_file = f"mock_output_{task_id}.txt"
        mock_path = os.path.join(cwd, mock_file)
        try:
            with open(mock_path, "w") as f:
                f.write(f"// Mock output for task: {task_id}\n")
                f.write(f"// Task: {task_description[:100]}\n")
                f.write("// This is a simulated Reasonix output.\n")
            files_modified = [mock_file]
        except OSError:
            files_modified = []

        return ReasonixResult(
            success=True,
            task_id=task_id,
            files_modified=files_modified,
            cost_usd=round(cost, 6),
            cache_hit_tokens=cache_hit,
            cache_miss_tokens=cache_miss,
            output=f"[mock] Task {task_id} completed via Reasonix {preset}",
        )

    def _parse_transcript(self) -> Tuple[float, int, int]:
        """Extract cost and cache metrics from latest transcript."""
        transcript_dir = Path.home() / ".reasonix" / "transcripts"
        if not transcript_dir.exists():
            return 0.0, 0, 0

        transcripts = sorted(
            transcript_dir.glob("*.jsonl"),
            key=lambda p: p.stat().st_mtime
        )
        if not transcripts:
            return 0.0, 0, 0

        latest = transcripts[-1]
        cost = 0.0
        cache_hit = 0
        cache_miss = 0

        try:
            with open(latest, "r") as f:
                for line in f:
                    entry = json.loads(line.strip())
                    if entry.get("type") == "usage":
                        cost += entry.get("cost_usd", 0)
                        cache_hit += entry.get("prompt_cache_hit_tokens", 0)
                        cache_miss += entry.get("prompt_cache_miss_tokens", 0)
        except (json.JSONDecodeError, KeyError):
            pass

        return cost, cache_hit, cache_miss

    def _get_modified_files(self, cwd: str) -> List[str]:
        """Get list of modified files via git diff."""
        try:
            result = subprocess.run(
                ["git", "diff", "--name-only"],
                cwd=cwd, capture_output=True, text=True, timeout=10
            )
            return [f.strip() for f in result.stdout.split("\n") if f.strip()]
        except Exception:
            return []

    def get_stats(self) -> Dict:
        """Return current session statistics."""
        entries = [e for e in self.cost_tracker.entries
                   if e.provider == "deepseek"]
        total_cost = sum(e.cost for e in entries)
        total_cache_hit = sum(e.cache_hit_tokens for e in entries)
        total_cache_miss = sum(e.cache_miss_tokens for e in entries)
        total_tokens = total_cache_hit + total_cache_miss

        return {
            "tasks_executed": len(entries),
            "total_cost_usd": round(total_cost, 6),
            "total_tokens": total_tokens,
            "cache_hit_rate": round(
                (total_cache_hit / total_tokens * 100) if total_tokens > 0 else 0, 1
            ),
            "mode": "mock" if self._mock_mode else "live",
            "health_ok": self._health_check_passed,
        }
