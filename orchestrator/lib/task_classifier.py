"""Task classifier for hybrid orchestration.

Classifies tasks as STRATEGIC (Claude-only) or TACTICAL (Reasonix-eligible)
based on keyword analysis, file paths, and security sensitivity.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


@dataclass
class ClassificationResult:
    classification: str  # "STRATEGIC" | "TACTICAL"
    confidence: float    # 0.0 – 1.0
    reasons: List[str] = field(default_factory=list)
    recommended_provider: str = "anthropic"  # "anthropic" | "deepseek"


# Keywords that force STRATEGIC classification regardless of other signals
STRATEGIC_KEYWORDS = [
    "authentication", "authorization", "auth", "oauth", "sso", "jwt",
    "password", "token", "secret", "api_key", "encrypt", "decrypt",
    "hash", "salt", "permission", "role", "admin",
    "security audit", "vulnerability", "threat model",
    "architecture", "design pattern", "schema design",
    "database migration", "data model",
    "api design", "contract", "rate limit",
    "payment", "billing", "financial",
    "compliance", "gdpr", "hipaa", "pci",
    "code review", "quality gate",
]

# Keywords that suggest TACTICAL classification
TACTICAL_KEYWORDS = [
    "boilerplate", "scaffold", "template",
    "unit test", "test case", "test coverage",
    "refactor", "rename", "extract method",
    "documentation", "docstring", "readme",
    "type annotation", "type hint",
    "import", "formatting", "lint",
    "simple bug", "typo", "minor fix",
    "crud", "create endpoint", "list endpoint",
    "component", "ui component",
]

# Blocked paths that force STRATEGIC
BLOCKED_PATH_PATTERNS = [
    r"(^|/)auth(/|\.[^/]*$)",
    r"(^|/)security(/|\.[^/]*$)",
    r"(^|/)crypto(/|\.[^/]*$)",
    r"(^|/)middleware(/|\.[^/]*$)",
    r"(^|/)prisma/migrations/",
    r"\.env",
    r"(^|/)config/[^/]*secret",
    r"(^|/)credentials",
    r"(^|/)api_keys",
]

# Files that are typically safe for TACTICAL execution
TACTICAL_PATH_PATTERNS = [
    r"\.test\.(ts|tsx|js|jsx|py)$",
    r"\.spec\.(ts|tsx|js|jsx|py)$",
    r"(^|/)components/.*\.tsx$",
    r"(^|/)routes/.*\.(ts|py)$",
    r"(^|/)utils/.*\.(ts|py)$",
    r"README\.md$",
    r"\.md$",
]


class TaskClassifier:
    """Classifies tasks for hybrid Claude+Reasonix orchestration."""

    def __init__(self, custom_strategic: Optional[List[str]] = None,
                 custom_tactical: Optional[List[str]] = None):
        self.strategic_keywords = STRATEGIC_KEYWORDS + (custom_strategic or [])
        self.tactical_keywords = TACTICAL_KEYWORDS + (custom_tactical or [])

    def classify(self, task_description: str,
                 target_files: Optional[List[str]] = None,
                 task_agent: Optional[str] = None) -> ClassificationResult:
        """Classify a task as STRATEGIC or TACTICAL.

        Args:
            task_description: The task's description text.
            target_files: Optional list of file paths the task will touch.
            task_agent: Optional agent type (coder, tester, etc.).

        Returns:
            ClassificationResult with the classification and confidence.
        """
        reasons: List[str] = []
        strategic_score = 0.0
        tactical_score = 0.0
        desc_lower = task_description.lower()

        # Rule 1: Always-strategic agents override everything
        if task_agent in ("security", "security-auditor", "reviewer",
                          "evaluator", "governor", "planner"):
            return ClassificationResult(
                classification="STRATEGIC",
                confidence=1.0,
                reasons=[f"Agent '{task_agent}' is always STRATEGIC"],
                recommended_provider="anthropic",
            )

        # Rule 2: Check for strategic keywords in description
        for keyword in self.strategic_keywords:
            if keyword.lower() in desc_lower:
                strategic_score += 0.25
                reasons.append(f"Strategic keyword: '{keyword}'")

        # Rule 3: Check for tactical keywords in description
        for keyword in self.tactical_keywords:
            if keyword.lower() in desc_lower:
                tactical_score += 0.20
                reasons.append(f"Tactical keyword: '{keyword}'")

        # Rule 4: Check target files
        if target_files:
            for filepath in target_files:
                blocked = self._is_path_blocked(filepath)
                if blocked:
                    strategic_score += 0.50
                    reasons.append(f"Blocked path: {filepath}")
                elif self._is_path_tactical(filepath):
                    tactical_score += 0.15
                    reasons.append(f"Tactical path: {filepath}")

        # Rule 5: Well-defined scope with clear acceptance criteria
        if "acceptance" in desc_lower or "spec" in desc_lower:
            tactical_score += 0.10

        # Rule 6: Empty or very short tasks with no signals default to STRATEGIC
        if not task_description.strip():
            return ClassificationResult(
                classification="STRATEGIC",
                confidence=1.0,
                reasons=["Empty description — default STRATEGIC"],
                recommended_provider="anthropic",
            )

        # Rule 7: Task length heuristic — very short tasks are usually tactical
        word_count = len(task_description.split())
        if word_count < 20:
            tactical_score += 0.10
        elif word_count > 200:
            strategic_score += 0.15

        # Decision: cap scores and decide
        strategic_score = min(strategic_score, 1.0)
        tactical_score = min(tactical_score, 1.0)

        if strategic_score >= tactical_score:
            return ClassificationResult(
                classification="STRATEGIC",
                confidence=min(strategic_score, 1.0),
                reasons=reasons or ["Default STRATEGIC (no strong TACTICAL signal)"],
                recommended_provider="anthropic",
            )
        else:
            confidence = tactical_score - strategic_score
            return ClassificationResult(
                classification="TACTICAL",
                confidence=min(confidence, 1.0),
                reasons=reasons or ["Default TACTICAL"],
                recommended_provider="deepseek",
            )

    def _is_path_blocked(self, filepath: str) -> bool:
        """Check if a file path is blocked for Reasonix execution."""
        import re
        for pattern in BLOCKED_PATH_PATTERNS:
            if re.search(pattern, filepath, re.IGNORECASE):
                return True
        return False

    def _is_path_tactical(self, filepath: str) -> bool:
        """Check if a file path suggests a TACTICAL task."""
        import re
        for pattern in TACTICAL_PATH_PATTERNS:
            if re.search(pattern, filepath, re.IGNORECASE):
                return True
        return False

    def classify_batch(self, tasks: List[Dict]) -> List[Tuple[Dict, ClassificationResult]]:
        """Classify a batch of tasks. Returns list of (task, result) pairs."""
        results = []
        for task in tasks:
            desc = task.get("description", "")
            files = task.get("target_files") or task.get("files", [])
            agent = task.get("agent")
            classification = self.classify(desc, files, agent)
            results.append((task, classification))
        return results

    def get_routing_summary(self, batch_results: List[Tuple[Dict, ClassificationResult]]) -> Dict:
        """Generate a routing summary for a batch of classified tasks."""
        strategic = [t for t, r in batch_results if r.classification == "STRATEGIC"]
        tactical = [t for t, r in batch_results if r.classification == "TACTICAL"]
        return {
            "total_tasks": len(batch_results),
            "strategic_count": len(strategic),
            "tactical_count": len(tactical),
            "strategic_task_ids": [t.get("id") for t in strategic],
            "tactical_task_ids": [t.get("id") for t in tactical],
            "estimated_cost_savings_pct": round(
                (len(tactical) / max(len(batch_results), 1)) * 93, 1
            ),  # TACTICAL tasks are ~93% cheaper via DeepSeek
        }
