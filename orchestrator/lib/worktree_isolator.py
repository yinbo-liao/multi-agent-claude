"""Git worktree isolation for parallel provider sessions.

Creates temporary git worktrees so that parallel Claude, DeepSeek,
and Resonix sessions can write files without conflicting. Each
provider gets its own isolated workspace.

Architecture:
    WorktreeIsolator
      ├── create(provider_name) → worktree path
      ├── cleanup(path) → remove worktree
      ├── list_worktrees() → active worktrees
      └── cleanup_all() → remove all managed worktrees

Usage:
    from orchestrator.lib.worktree_isolator import WorktreeIsolator

    isolator = WorktreeIsolator()
    path = isolator.create("deepseek", branch="task/TASK-001")
    # Execute task in path...
    isolator.cleanup(path, keep_changes=False)
"""

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class WorktreeInfo:
    """Information about a managed worktree."""
    path: str
    branch: str
    provider: str
    task_id: str
    created_at: str
    base_ref: str = "HEAD"


class WorktreeIsolator:
    """Manages isolated git worktrees for parallel provider execution.

    Each provider session gets its own git worktree so file writes
    from parallel Claude, DeepSeek, and Resonix sessions never conflict.
    """

    def __init__(self, base_dir: Optional[str] = None):
        """Initialize the worktree isolator.

        Args:
            base_dir: Root directory for worktrees. Defaults to .claude/worktrees/.
        """
        self.base_dir = Path(base_dir) if base_dir else Path(".claude/worktrees")
        self._managed: Dict[str, WorktreeInfo] = {}

    # ---- Worktree Management ----

    def create(
        self,
        provider: str,
        task_id: str = "",
        base_ref: str = "HEAD",
        branch_prefix: str = "claude-worker",
    ) -> str:
        """Create an isolated git worktree for a provider session.

        Args:
            provider: Provider name (deepseek, anthropic, resonix).
            task_id: Associated task ID for tracking.
            base_ref: Git ref to branch from.
            branch_prefix: Prefix for the worktree branch name.

        Returns:
            Absolute path to the worktree directory.

        Raises:
            RuntimeError: If git worktree creation fails.
        """
        self.base_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        safe_provider = provider.replace("/", "-").replace(" ", "-")
        branch = f"{branch_prefix}/{safe_provider}/{timestamp}"
        if task_id:
            branch = f"{branch_prefix}/{task_id}-{safe_provider}-{timestamp}"
        worktree_path = self.base_dir / f"{safe_provider}-{timestamp}"

        try:
            result = subprocess.run(
                ["git", "worktree", "add", str(worktree_path), "-b", branch],
                capture_output=True, text=True, timeout=30,
                cwd=os.getcwd(),
            )
            if result.returncode != 0:
                # Worktree may already exist — try with --force
                result = subprocess.run(
                    ["git", "worktree", "add", "--force", str(worktree_path), "-b", branch],
                    capture_output=True, text=True, timeout=30,
                    cwd=os.getcwd(),
                )

            if result.returncode != 0:
                # Fallback: create a directory copy (git-less isolation)
                return self._create_fallback_isolation(provider, task_id)

        except (subprocess.TimeoutExpired, FileNotFoundError):
            return self._create_fallback_isolation(provider, task_id)

        info = WorktreeInfo(
            path=str(worktree_path),
            branch=branch,
            provider=provider,
            task_id=task_id,
            created_at=datetime.now().isoformat(),
            base_ref=base_ref,
        )
        self._managed[str(worktree_path)] = info
        return str(worktree_path)

    def cleanup(self, path: str, keep_changes: bool = False) -> bool:
        """Remove a worktree and its branch.

        Args:
            path: Worktree path to remove.
            keep_changes: If True, leave the worktree on disk.

        Returns:
            True if cleanup succeeded.
        """
        if keep_changes:
            return True

        worktree_path = Path(path)
        if not worktree_path.exists():
            self._managed.pop(path, None)
            return True

        info = self._managed.get(path)
        branch = info.branch if info else None

        try:
            # Remove worktree
            if branch:
                subprocess.run(
                    ["git", "worktree", "remove", str(worktree_path), "--force"],
                    capture_output=True, text=True, timeout=30,
                    cwd=os.getcwd(),
                )
                # Delete the branch
                subprocess.run(
                    ["git", "branch", "-D", branch],
                    capture_output=True, text=True, timeout=10,
                    cwd=os.getcwd(),
                )
            else:
                # Just delete the directory
                shutil.rmtree(str(worktree_path), ignore_errors=True)
        except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
            pass

        # Remove from managed list
        self._managed.pop(path, None)

        # Prune worktree references
        try:
            subprocess.run(
                ["git", "worktree", "prune"],
                capture_output=True, text=True, timeout=10,
                cwd=os.getcwd(),
            )
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass

        return True

    def cleanup_all(self) -> int:
        """Remove all managed worktrees.

        Returns:
            Number of worktrees cleaned up.
        """
        count = 0
        for path in list(self._managed.keys()):
            if self.cleanup(path, keep_changes=False):
                count += 1
        return count

    def list_worktrees(self) -> List[WorktreeInfo]:
        """List all actively managed worktrees.

        Returns:
            List of WorktreeInfo for active worktrees.
        """
        # Also check git for any worktrees we didn't create
        active = list(self._managed.values())
        try:
            result = subprocess.run(
                ["git", "worktree", "list", "--porcelain"],
                capture_output=True, text=True, timeout=10,
                cwd=os.getcwd(),
            )
            # Parse porcelain output for worktree paths under our base_dir
            for line in (result.stdout or "").splitlines():
                if line.startswith("worktree "):
                    wt_path = line.replace("worktree ", "").strip()
                    if str(self.base_dir) in wt_path:
                        if wt_path not in self._managed:
                            active.append(WorktreeInfo(
                                path=wt_path, branch="unknown",
                                provider="unknown", task_id="",
                                created_at="unknown",
                            ))
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass

        return active

    # ---- Helpers ----

    def _create_fallback_isolation(self, provider: str, task_id: str) -> str:
        """Create a directory-based isolation when git worktrees unavailable.

        Copies the project (excluding .git, .venv, node_modules) to a
        temp directory for isolated execution.

        Args:
            provider: Provider name.
            task_id: Task ID.

        Returns:
            Path to isolated directory.
        """
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        safe_provider = provider.replace("/", "-").replace(" ", "-")
        iso_dir = self.base_dir / f"{safe_provider}-{timestamp}-fallback"
        iso_dir.mkdir(parents=True, exist_ok=True)

        # Symlink or copy minimal project structure
        project_root = Path.cwd()
        for item in project_root.iterdir():
            if item.name in (".git", ".venv", "node_modules", "__pycache__",
                             ".claude/worktrees", "mock_output_"):
                continue
            dest = iso_dir / item.name
            try:
                if item.is_dir():
                    shutil.copytree(str(item), str(dest), symlinks=True,
                                   ignore=shutil.ignore_patterns(
                                       "__pycache__", "*.pyc", ".git"))
                else:
                    shutil.copy2(str(item), str(dest))
            except (OSError, shutil.Error):
                pass

        info = WorktreeInfo(
            path=str(iso_dir), branch="fallback", provider=provider,
            task_id=task_id, created_at=datetime.now().isoformat(),
        )
        self._managed[str(iso_dir)] = info
        return str(iso_dir)

    def get_path_for_task(self, task_id: str) -> Optional[str]:
        """Find the worktree path for a specific task.

        Args:
            task_id: Task ID to search for.

        Returns:
            Worktree path or None if not found.
        """
        for info in self._managed.values():
            if info.task_id == task_id:
                return info.path
        return None
