"""Task classifier for hybrid orchestration.

Classifies tasks as STRATEGIC (Claude-only), TACTICAL (Reasonix-eligible),
or REASONING (spec/architecture-focused models) based on keyword analysis,
file paths, task complexity, and security sensitivity.

v3.0: Evolved from binary to 3-category classification with complexity scoring.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


@dataclass
class ClassificationResult:
    classification: str  # "STRATEGIC" | "TACTICAL" | "REASONING"
    confidence: float    # 0.0 – 1.0
    reasons: List[str] = field(default_factory=list)
    recommended_provider: str = "anthropic"  # "anthropic" | "deepseek" | "resonix"
    recommended_model: str = ""              # Specific model suggestion
    complexity_score: float = 0.0            # 0.0 (simple) – 1.0 (complex)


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

# Keywords that suggest REASONING classification (spec/architecture generation)
REASONING_KEYWORDS = [
    # Spec generation
    "generate spec", "create spec", "write spec", "openspec",
    "specification document", "spec document",
    # Architecture & design
    "design system", "system design", "architectural decision",
    "architecture review", "design review",
    # NFR & analysis
    "non-functional requirement", "nfr analysis",
    "performance analysis", "scalability analysis",
    "risk assessment", "trade-off analysis",
    # Technology decisions
    "technology selection", "stack evaluation", "framework comparison",
    "comparative analysis", "evaluate options",
    # API & data design
    "api contract design", "openapi spec",
    "data model design", "entity relationship",
    # Strategy
    "migration strategy", "deployment architecture",
    "cost estimation", "capacity planning",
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
        """Classify a task as STRATEGIC, TACTICAL, or REASONING.

        Uses 8 rules across keyword analysis, file paths, complexity
        scoring, and agent type to determine the optimal routing.

        Args:
            task_description: The task's description text.
            target_files: Optional list of file paths the task will touch.
            task_agent: Optional agent type (coder, tester, etc.).

        Returns:
            ClassificationResult with classification, confidence,
            recommended provider/model, and complexity score.
        """
        reasons: List[str] = []
        strategic_score = 0.0
        tactical_score = 0.0
        reasoning_score = 0.0
        desc_lower = task_description.lower()

        # Rule 1: Always-strategic agents override everything
        if task_agent in ("security", "security-auditor", "reviewer",
                          "evaluator", "governor"):
            return ClassificationResult(
                classification="STRATEGIC",
                confidence=1.0,
                reasons=[f"Agent '{task_agent}' is always STRATEGIC"],
                recommended_provider="anthropic",
                recommended_model="claude-opus-4-6",
            )
        # Planner agent: only favors REASONING if task involves design/spec work
        if task_agent == "planner":
            design_signals = ("design", "spec", "architecture", "plan", "analysis",
                            "evaluate", "propose", "recommend", "strategy")
            if any(sig in desc_lower for sig in design_signals):
                reasoning_score += 0.30
                reasons.append("Planner agent with design/spec content")
            # If task is clearly simple/implementation, planner does not force REASONING
            if all(sig not in desc_lower for sig in design_signals):
                reasons.append("Planner agent with simple task — default STRATEGIC")

        # Rule 2: Check for reasoning/spec keywords
        for keyword in REASONING_KEYWORDS:
            if keyword.lower() in desc_lower:
                reasoning_score += 0.30
                reasons.append(f"Reasoning keyword: '{keyword}'")

        # Rule 3: Check for strategic keywords in description
        for keyword in self.strategic_keywords:
            if keyword.lower() in desc_lower:
                strategic_score += 0.25
                reasons.append(f"Strategic keyword: '{keyword}'")

        # Rule 4: Check for tactical keywords in description
        for keyword in self.tactical_keywords:
            if keyword.lower() in desc_lower:
                tactical_score += 0.20
                reasons.append(f"Tactical keyword: '{keyword}'")

        # Rule 5: Check target files
        if target_files:
            for filepath in target_files:
                blocked = self._is_path_blocked(filepath)
                if blocked:
                    strategic_score += 0.50
                    reasons.append(f"Blocked path: {filepath}")
                elif self._is_path_tactical(filepath):
                    tactical_score += 0.15
                    reasons.append(f"Tactical path: {filepath}")

        # Rule 6: Well-defined scope with clear acceptance criteria
        if "acceptance" in desc_lower:
            tactical_score += 0.10
        # "spec" alone favors tactical only if not a generation/design context
        if "spec" in desc_lower and not any(
            kw in desc_lower for kw in ("generate spec", "create spec", "design spec")
        ):
            tactical_score += 0.05

        # Rule 7: Empty or very short tasks with no signals default to STRATEGIC
        if not task_description.strip():
            return ClassificationResult(
                classification="STRATEGIC",
                confidence=1.0,
                reasons=["Empty description — default STRATEGIC"],
                recommended_provider="anthropic",
                recommended_model="claude-sonnet-4-6",
            )

        # Rule 8: Task length and complexity heuristics
        word_count = len(task_description.split())
        if word_count < 20:
            tactical_score += 0.10
        elif word_count > 200:
            strategic_score += 0.10
            reasoning_score += 0.05  # Long specs may need reasoning

        # Cap all scores at 1.0
        strategic_score = min(strategic_score, 1.0)
        tactical_score = min(tactical_score, 1.0)
        reasoning_score = min(reasoning_score, 1.0)

        # Calculate complexity score (0.0 = simple, 1.0 = complex)
        complexity_score = self._calculate_complexity(
            task_description, target_files or []
        )

        # Decision: highest score wins
        scores = {
            "STRATEGIC": strategic_score,
            "TACTICAL": tactical_score,
            "REASONING": reasoning_score,
        }
        winner = max(scores, key=scores.get)
        winning_score = scores[winner]

        # Confidence: how much the winner beats the second place
        sorted_scores = sorted(scores.values(), reverse=True)
        margin = sorted_scores[0] - sorted_scores[1] if len(sorted_scores) > 1 else 0.5
        confidence = 0.5 + margin

        # Determine provider and model
        provider_map = {
            "STRATEGIC": "anthropic",
            "TACTICAL": "deepseek",
            "REASONING": "resonix",
        }
        model_map = {
            "STRATEGIC": "claude-opus-4-6" if complexity_score > 0.6 else "claude-sonnet-4-6",
            "TACTICAL": "deepseek-v4-flash" if complexity_score < 0.4 else "deepseek-v4-pro",
            "REASONING": "resonix-reasoner-v2",
        }

        return ClassificationResult(
            classification=winner,
            confidence=round(min(confidence, 1.0), 2),
            reasons=reasons or [f"Default {winner} (no strong signal)"],
            recommended_provider=provider_map[winner],
            recommended_model=model_map[winner],
            complexity_score=round(complexity_score, 2),
        )

    def _calculate_complexity(
        self,
        task_description: str,
        target_files: List[str],
    ) -> float:
        """Calculate task complexity score from 0.0 (simple) to 1.0 (complex).

        Factors:
        - Description length (longer = more complex)
        - Number of target files (more files = more complex)
        - Domain-specific terminology density
        - Presence of cross-cutting concerns
        """
        score = 0.0
        desc_lower = task_description.lower()
        word_count = len(task_description.split())

        # Length factor: 0-50 words = simple, 200+ words = complex
        if word_count <= 50:
            score += 0.0
        elif word_count <= 100:
            score += 0.2
        elif word_count <= 200:
            score += 0.4
        else:
            score += 0.6

        # File count factor
        file_count = len(target_files)
        if file_count <= 1:
            score += 0.0
        elif file_count <= 3:
            score += 0.1
        elif file_count <= 10:
            score += 0.2
        else:
            score += 0.4

        # Domain complexity keywords
        complex_domains = [
            "distributed", "concurrent", "transaction", "rollback",
            "cache", "consistency", "replication", "sharding",
            "async", "event sourcing", "cqrs", "saga",
            "circuit breaker", "bulkhead", "backpressure",
            "consensus", "raft", "paxos", "leader election",
            "encryption", "signature", "certificate",
        ]
        domain_hits = sum(1 for kw in complex_domains if kw in desc_lower)
        score += min(domain_hits * 0.15, 0.5)

        # Cross-cutting concerns
        cross_cutting = [
            "migration", "backward compatib", "deprecation",
            "multi-tenant", "rate limit", "throttl",
            "audit log", "trace", "metric", "monitor",
            "failover", "disaster recover", "backup",
        ]
        cc_hits = sum(1 for kw in cross_cutting if kw in desc_lower)
        score += min(cc_hits * 0.1, 0.3)

        return min(score, 1.0)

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
        reasoning = [t for t, r in batch_results if r.classification == "REASONING"]

        total = max(len(batch_results), 1)

        return {
            "total_tasks": len(batch_results),
            "strategic_count": len(strategic),
            "tactical_count": len(tactical),
            "reasoning_count": len(reasoning),
            "strategic_task_ids": [t.get("id") for t in strategic],
            "tactical_task_ids": [t.get("id") for t in tactical],
            "reasoning_task_ids": [t.get("id") for t in reasoning],
            "estimated_cost_savings_pct": round(
                ((len(tactical) * 93) + (len(reasoning) * 40)) / total, 1
            ),
            "avg_complexity": round(
                sum(r.complexity_score for _, r in batch_results) / total, 2
            ),
            "provider_distribution": {
                "anthropic": len(strategic),
                "deepseek": len(tactical),
                "resonix": len(reasoning),
            },
        }
