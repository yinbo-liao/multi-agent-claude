"""Telemetry collector and git-tracked cost attribution.

Collects provider latency, token usage, cache efficiency, and cost
metrics in real-time. Attributes costs to git commits for per-feature
cost tracking and budget governance.

Architecture:
    TelemetryCollector
      ├── record(provider, response) → log datapoint
      ├── get_session_stats() → live session statistics
      ├── get_provider_breakdown() → per-provider metrics
      └── export_json() → full telemetry dump

    CostAttributor
      ├── tag_commit(cost_data) → append cost to git notes
      ├── get_feature_cost(feature_id) → aggregate by feature
      └── generate_report() → per-feature cost breakdown

Usage:
    from orchestrator.lib.telemetry import TelemetryCollector, CostAttributor

    telemetry = TelemetryCollector()
    telemetry.record("deepseek", response)

    attributor = CostAttributor()
    attributor.tag_commit("FEAT-001", {"cost": 0.15, "tokens": 5000})
"""

import json
import os
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from orchestrator.lib.provider_adapters import ProviderResponse


# ------------------------------------------------------------------
# Telemetry Datapoint
# ------------------------------------------------------------------

@dataclass
class TelemetryPoint:
    """A single telemetry datapoint."""
    timestamp: str
    provider: str
    model: str
    task_id: str
    input_tokens: int = 0
    output_tokens: int = 0
    cache_hit_tokens: int = 0
    cache_miss_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    success: bool = True
    attempt: int = 1
    preset: str = ""
    classification: str = ""


# ------------------------------------------------------------------
# Telemetry Collector
# ------------------------------------------------------------------

class TelemetryCollector:
    """Real-time telemetry collection across all provider calls.

    Tracks latency, token usage, cache efficiency, and cost per
    provider, model, task, and classification.
    """

    def __init__(self, memory_dir: Optional[str] = None):
        """Initialize the collector.

        Args:
            memory_dir: Path to memory directory for persistence.
        """
        self.memory_dir = Path(memory_dir) if memory_dir else Path(".claude/memory")
        self.points: List[TelemetryPoint] = []
        self._start_time = time.time()

    def record(
        self,
        provider: str,
        response: ProviderResponse,
        task_id: str = "",
        classification: str = "",
        preset: str = "",
    ) -> None:
        """Record a telemetry datapoint from a provider response.

        Args:
            provider: Provider name (deepseek, anthropic, resonix).
            response: ProviderResponse from an adapter.
            task_id: Associated task ID.
            classification: Task classification (STRATEGIC/TACTICAL/REASONING).
            preset: Escalation preset used (flash, pro, claude, reasoning).
        """
        point = TelemetryPoint(
            timestamp=datetime.now().isoformat(),
            provider=provider,
            model=response.model,
            task_id=task_id,
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
            cache_hit_tokens=response.cache_hit_tokens,
            cache_miss_tokens=response.cache_miss_tokens,
            cost_usd=response.cost_usd,
            latency_ms=response.latency_ms,
            success=not bool(response.error),
            attempt=response.attempt,
            preset=preset,
            classification=classification,
        )
        self.points.append(point)

    # ---- Statistics ----

    def get_session_stats(self) -> Dict[str, Any]:
        """Get live session statistics.

        Returns:
            Dict with totals, averages, and per-provider breakdown.
        """
        if not self.points:
            return self._empty_stats()

        total_cost = sum(p.cost_usd for p in self.points)
        total_tokens = sum(p.input_tokens + p.output_tokens for p in self.points)
        total_latency = sum(p.latency_ms for p in self.points)
        success_count = sum(1 for p in self.points if p.success)
        elapsed = max(time.time() - self._start_time, 1)

        return {
            "session": {
                "duration_seconds": round(elapsed, 1),
                "total_calls": len(self.points),
                "success_count": success_count,
                "success_rate": round((success_count / len(self.points)) * 100, 1),
            },
            "tokens": {
                "total": total_tokens,
                "input": sum(p.input_tokens for p in self.points),
                "output": sum(p.output_tokens for p in self.points),
                "avg_per_call": round(total_tokens / len(self.points), 1),
            },
            "cost": {
                "total_usd": round(total_cost, 6),
                "avg_per_call_usd": round(total_cost / len(self.points), 6),
                "per_minute_usd": round(total_cost / (elapsed / 60), 6),
            },
            "latency": {
                "total_ms": round(total_latency, 1),
                "avg_ms": round(total_latency / len(self.points), 1),
                "p95_ms": self._percentile([p.latency_ms for p in self.points], 95),
            },
            "cache": {
                "total_hit_tokens": sum(p.cache_hit_tokens for p in self.points),
                "total_miss_tokens": sum(p.cache_miss_tokens for p in self.points),
                "hit_rate": self._cache_hit_rate(),
            },
        }

    def get_provider_breakdown(self) -> Dict[str, Dict]:
        """Get per-provider metrics breakdown.

        Returns:
            Dict mapping provider name to stats dict.
        """
        breakdown: Dict[str, Dict[str, Any]] = {}
        for point in self.points:
            p = point.provider
            if p not in breakdown:
                breakdown[p] = {
                    "calls": 0, "success": 0, "total_cost": 0.0,
                    "total_tokens": 0, "total_latency_ms": 0.0,
                    "cache_hit": 0, "cache_miss": 0,
                }
            b = breakdown[p]
            b["calls"] += 1
            if point.success:
                b["success"] += 1
            b["total_cost"] += point.cost_usd
            b["total_tokens"] += point.input_tokens + point.output_tokens
            b["total_latency_ms"] += point.latency_ms
            b["cache_hit"] += point.cache_hit_tokens
            b["cache_miss"] += point.cache_miss_tokens

        for p, b in breakdown.items():
            b["cost_usd"] = round(b["total_cost"], 6)
            b["avg_latency_ms"] = round(b["total_latency_ms"] / max(b["calls"], 1), 1)
            b["success_rate"] = round((b["success"] / max(b["calls"], 1)) * 100, 1)
            total_cache = b["cache_hit"] + b["cache_miss"]
            b["cache_hit_rate"] = round((b["cache_hit"] / max(total_cache, 1)) * 100, 1)

        return {p: {k: v for k, v in b.items() if not k.startswith("total_")}
                for p, b in breakdown.items()}

    def get_classification_breakdown(self) -> Dict[str, Dict]:
        """Get per-classification cost and token metrics.

        Returns:
            Dict mapping classification to stats.
        """
        breakdown: Dict[str, Dict] = {}
        for point in self.points:
            cls = point.classification or "UNCLASSIFIED"
            if cls not in breakdown:
                breakdown[cls] = {"calls": 0, "cost": 0.0, "tokens": 0}
            breakdown[cls]["calls"] += 1
            breakdown[cls]["cost"] += point.cost_usd
            breakdown[cls]["tokens"] += point.input_tokens + point.output_tokens

        for cls, b in breakdown.items():
            b["cost_usd"] = round(b["cost"], 4)
            b["avg_cost"] = round(b["cost"] / max(b["calls"], 1), 6)

        return breakdown

    def export_json(self) -> str:
        """Export all telemetry as JSON string.

        Returns:
            JSON string with full telemetry data.
        """
        data = {
            "exported_at": datetime.now().isoformat(),
            "session_stats": self.get_session_stats(),
            "provider_breakdown": self.get_provider_breakdown(),
            "classification_breakdown": self.get_classification_breakdown(),
            "datapoints": [
                {
                    "timestamp": p.timestamp,
                    "provider": p.provider,
                    "model": p.model,
                    "task_id": p.task_id,
                    "cost_usd": p.cost_usd,
                    "latency_ms": p.latency_ms,
                    "tokens": p.input_tokens + p.output_tokens,
                    "cache_hit": p.cache_hit_tokens,
                    "cache_miss": p.cache_miss_tokens,
                    "classification": p.classification,
                    "preset": p.preset,
                    "success": p.success,
                }
                for p in self.points
            ],
        }
        return json.dumps(data, indent=2)

    # ---- Helpers ----

    def _cache_hit_rate(self) -> float:
        total_hit = sum(p.cache_hit_tokens for p in self.points)
        total_miss = sum(p.cache_miss_tokens for p in self.points)
        total = total_hit + total_miss
        return round((total_hit / total) * 100, 1) if total > 0 else 0.0

    @staticmethod
    def _percentile(values: List[float], pct: float) -> float:
        if not values:
            return 0.0
        sorted_vals = sorted(values)
        idx = int(len(sorted_vals) * pct / 100)
        return round(sorted_vals[min(idx, len(sorted_vals) - 1)], 1)

    @staticmethod
    def _empty_stats() -> Dict[str, Any]:
        return {
            "session": {"duration_seconds": 0, "total_calls": 0,
                        "success_count": 0, "success_rate": 0.0},
            "tokens": {"total": 0, "input": 0, "output": 0, "avg_per_call": 0},
            "cost": {"total_usd": 0, "avg_per_call_usd": 0, "per_minute_usd": 0},
            "latency": {"total_ms": 0, "avg_ms": 0, "p95_ms": 0},
            "cache": {"total_hit_tokens": 0, "total_miss_tokens": 0, "hit_rate": 0.0},
        }


# ------------------------------------------------------------------
# Cost Attributor
# ------------------------------------------------------------------

class CostAttributor:
    """Attributes API costs to git commits for per-feature tracking.

    Uses git notes to store cost metadata on commits without
    modifying the commit itself. Enables per-feature cost analysis
    and budget governance.
    """

    NOTES_REF = "refs/notes/cost-attribution"

    def __init__(self, repo_path: Optional[str] = None):
        """Initialize the cost attributor.

        Args:
            repo_path: Path to git repository. Defaults to cwd.
        """
        self.repo_path = repo_path or os.getcwd()

    def tag_commit(
        self,
        feature_id: str,
        cost_data: Dict[str, Any],
        commit_hash: str = "HEAD",
    ) -> bool:
        """Attach cost metadata to a git commit via git notes.

        Args:
            feature_id: Feature or task identifier.
            cost_data: Dict with cost_usd, tokens, provider breakdown.
            commit_hash: Git commit to tag. Defaults to HEAD.

        Returns:
            True if tagging succeeded.
        """
        note_data = {
            "feature_id": feature_id,
            "timestamp": datetime.now().isoformat(),
            "cost_usd": cost_data.get("cost_usd", cost_data.get("total_cost_usd", 0)),
            "total_tokens": cost_data.get("total_tokens", cost_data.get("tokens", 0)),
            "providers": cost_data.get("providers", {}),
            "classification": cost_data.get("classification", ""),
        }

        try:
            note_json = json.dumps(note_data, indent=2)

            # Write note to temp file
            tmp_path = Path(self.repo_path) / ".git" / "COST_NOTE_TMP"
            tmp_path.write_text(note_json, encoding="utf-8")

            result = subprocess.run(
                ["git", "notes", "--ref", self.NOTES_REF, "add",
                 "-F", str(tmp_path), commit_hash],
                capture_output=True, text=True, timeout=10,
                cwd=self.repo_path,
            )
            tmp_path.unlink(missing_ok=True)

            return result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
            return False

    def get_commit_cost(self, commit_hash: str = "HEAD") -> Optional[Dict[str, Any]]:
        """Read cost metadata from a commit's git notes.

        Args:
            commit_hash: Git commit to read.

        Returns:
            Cost data dict or None if no note exists.
        """
        try:
            result = subprocess.run(
                ["git", "notes", "--ref", self.NOTES_REF, "show", commit_hash],
                capture_output=True, text=True, timeout=10,
                cwd=self.repo_path,
            )
            if result.returncode != 0:
                return None
            return json.loads(result.stdout)
        except (json.JSONDecodeError, subprocess.TimeoutExpired,
                FileNotFoundError):
            return None

    def get_feature_cost(self, feature_id: str) -> Dict[str, Any]:
        """Aggregate all costs for a feature across commits.

        Args:
            feature_id: Feature identifier to aggregate.

        Returns:
            Dict with total_cost, commit_count, and per-commit details.
        """
        try:
            # List all commits with cost notes
            result = subprocess.run(
                ["git", "log", "--format=%H", "--notes", self.NOTES_REF],
                capture_output=True, text=True, timeout=30,
                cwd=self.repo_path,
            )

            commits = [
                line.strip() for line in (result.stdout or "").splitlines()
                if line.strip()
            ]
        except (subprocess.TimeoutExpired, FileNotFoundError):
            commits = []

        total_cost = 0.0
        total_tokens = 0
        matching_commits = []

        for commit in commits:
            note = self.get_commit_cost(commit)
            if note and note.get("feature_id") == feature_id:
                total_cost += note.get("cost_usd", 0)
                total_tokens += note.get("total_tokens", 0)
                matching_commits.append({
                    "commit": commit[:12],
                    "cost_usd": note.get("cost_usd", 0),
                    "tokens": note.get("total_tokens", 0),
                    "timestamp": note.get("timestamp", ""),
                })

        return {
            "feature_id": feature_id,
            "total_cost_usd": round(total_cost, 4),
            "total_tokens": total_tokens,
            "commit_count": len(matching_commits),
            "commits": matching_commits,
        }

    def generate_report(self, feature_ids: Optional[List[str]] = None) -> Dict[str, Any]:
        """Generate a per-feature cost report.

        Args:
            feature_ids: Optional list of feature IDs to report on.

        Returns:
            Dict with per-feature costs and totals.
        """
        report: Dict[str, Any] = {
            "generated_at": datetime.now().isoformat(),
            "features": {},
            "totals": {"total_cost_usd": 0.0, "total_tokens": 0, "feature_count": 0},
        }

        ids = feature_ids or []
        if not ids:
            # Auto-discover features from git notes
            try:
                result = subprocess.run(
                    ["git", "log", "--format=%H", "--notes", self.NOTES_REF],
                    capture_output=True, text=True, timeout=30,
                    cwd=self.repo_path,
                )
                commits = [
                    line.strip() for line in (result.stdout or "").splitlines()
                    if line.strip()
                ]
                seen = set()
                for commit in commits:
                    note = self.get_commit_cost(commit)
                    if note:
                        fid = note.get("feature_id", "")
                        if fid and fid not in seen:
                            ids.append(fid)
                            seen.add(fid)
            except (subprocess.TimeoutExpired, FileNotFoundError):
                pass

        for fid in ids:
            feature_cost = self.get_feature_cost(fid)
            report["features"][fid] = feature_cost
            report["totals"]["total_cost_usd"] += feature_cost["total_cost_usd"]
            report["totals"]["total_tokens"] += feature_cost["total_tokens"]
            report["totals"]["feature_count"] += 1

        report["totals"]["total_cost_usd"] = round(report["totals"]["total_cost_usd"], 4)
        return report
