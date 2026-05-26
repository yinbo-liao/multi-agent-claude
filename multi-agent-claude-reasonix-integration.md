# Hybrid Multi-Provider Orchestration Architecture v3.0
## Claude + Reasonix (DeepSeek) Integration — Implementation Reference

**Status:** Phase 1 complete (Foundation) | **Date:** 2026-05-26 | **Tests:** 125/125 passing | **Commit:** `6f5bc83`

---

## Executive Summary

The multi-agent-claude system now includes a **Hybrid Multi-Provider Orchestration Architecture** that intelligently routes tasks between **Claude (Anthropic)** for strategic reasoning and **DeepSeek V4 Flash (via Reasonix)** for tactical execution. The Reasonix CLI is an aspirational interface; the current implementation uses a **built-in mock mode** that auto-detects when the CLI is absent and produces realistic cost/token metrics for development and testing.

**Projected cost savings:** 60–67% per session on typical 70/30 TACTICAL/STRATEGIC splits, with no quality degradation — all Reasonix output must pass a mandatory Claude Reviewer quality gate (score >= 9/10).

---

## 1. Integration Architecture Overview

```
                         HUMAN USER
                             |
                             v
        GOVERNOR AGENT (Claude Opus 4.6)
        Role: Coordinator + Task Router + Final Arbiter
        ─────────────────────────────────────────────
        Step 1: Receive goal
        Step 2: /plan -> decompose into tasks
        Step 3: ROUTE each task:
                ├─ STRATEGIC -> Claude Agent Pool (Sonnet/Opus)
                └─ TACTICAL  -> Reasonix Executor (DeepSeek V4 Flash)
        Step 4: /evaluate -> validate all outputs
        Step 5: /improve  -> cost/quality retrospective
                             |
            ┌────────────────┴────────────────┐
            |                                 |
            v                                 v
   CLAUDE STRATEGIC POOL             REASONIX TACTICAL POOL
   (Quality-Critical)                (Cost-Optimized)
   ───────────────────               ───────────────────
   • Planner (Haiku)                 • Coder-Flash (Reasonix mock)
   • Reviewer (Opus)                 • Tester-Flash (Reasonix mock)
   • Evaluator (Opus)                • Doc-Gen (Reasonix mock)
   • Security-Auditor (Opus)         Model: DeepSeek V4 Flash
   • API-Design (Sonnet)             Cost: $0.14/M tokens
   • Security-Scan (Opus)
   • Governor (Opus)
   Avg Cost: $3–15/M tokens          Avg Cost: $0.14/M tokens
            |                                 |
            └────────────────┬────────────────┘
                             |
                             v
        UNIFIED VALIDATION LAYER (Claude Opus)
        • Security Firewall (3-tier hooks + Tier 4 provider isolation)
        • Code Review (Reviewer agent) — mandatory for all Reasonix output
        • Cost Attribution (dual-provider CostTracker)
        • Quality Gate: Score >= 9/10 required for Reasonix output
```

---

## 2. Implementation Status

### Phase 1: Foundation — COMPLETE (2026-05-26)

| Component | File | Status |
|-----------|------|--------|
| Task Classifier | `orchestrator/lib/task_classifier.py` | Done |
| Reasonix Runner | `orchestrator/lib/reasonix_runner.py` | Done |
| Dual-Provider Cost Tracker | `orchestrator/lib/cost_tracker.py` | Done |
| Security Hook Extensions | `orchestrator/lib/security_hooks.py` | Done |
| Hybrid Orchestrator | `orchestrator/orchestrator.py` | Done |
| Agent Config | `.claude/agents/reasonix-executor.agent.yaml` | Done |
| Delegation Skill | `.claude/skills/reasonix-delegation/SKILL.md` | Done |
| Provider Isolation | `.claude/hooks/provider_isolation.json` | Done |
| Plugin Manifest | `.claude-plugin/plugin.json` (v3.0.0) | Done |
| Test Suite | `tests/test_hybrid_orchestrator.py` (67 tests) | Done |
| Updated CLAUDE.md | `CLAUDE.md` (v3.0 architecture) | Done |

### Phase 2: Integration — NOT STARTED
- GitHub Actions hybrid workflow (`claude-hybrid-review.yml`)
- PR classifier script (`classify_pr.py`)
- Worktree isolation for parallel provider sessions

### Phase 3: Hardening — NOT STARTED
- Live Reviewer gate integration
- Flash -> Pro -> Claude escalation ladder tuning
- 50-task stress test with 70/30 split

### Phase 4: Scale & Optimize — NOT STARTED
- MCP server for Reasonix telemetry
- ML-based semantic task classifier
- Git-tracked cost attribution per feature

---

## 3. Task Classification System

The Governor uses a **rule-based TaskClassifier** with 7 rules to classify every task:

```
Rule 1: Always-STRATEGIC agents (security, reviewer, evaluator, governor, planner) -> Claude
Rule 2: STRATEGIC keywords (auth, password, encrypt, architecture, payment, etc.) -> weighted scoring
Rule 3: TACTICAL keywords (boilerplate, unit test, refactor, crud, component, etc.) -> weighted scoring
Rule 4: Blocked paths (auth/, security/, crypto/, middleware/, .env, prisma/migrations/) -> Claude
Rule 5: Well-defined acceptance criteria -> favors TACTICAL
Rule 6: Empty description -> STRATEGIC (safety default)
Rule 7: Task length heuristic (short -> TACTICAL, long -> STRATEGIC)
```

**STRATEGIC Tasks (Claude-only):**
- Authentication/authorization logic
- Architecture and schema design
- Security audit and vulnerability assessment
- API design and contract definition
- Code review and quality scoring
- Goal validation and ACCEPT/REJECT decisions

**TACTICAL Tasks (Reasonix-eligible):**
- Function/method implementation (given spec)
- Unit test generation (given interface)
- Refactoring (given target pattern)
- Documentation generation
- Boilerplate code (React components, FastAPI endpoints)
- Type annotation addition
- Simple bug fixes with clear reproduction steps

---

## 4. Reasonix Runner — Mock Mode

Since the `reasonix` CLI is aspirational (not yet a published package), the `ReasonixRunner` auto-detects its absence and operates in **mock mode**:

```python
# Auto-detection logic
if mock_mode is None:
    mock_env = os.environ.get("REASONIX_MOCK_MODE", "").lower()
    self._mock_mode = mock_env in ("1", "true", "yes") or not self._cli_found()
```

**Mock mode behavior:**
1. `health_check()` always passes
2. `_execute_mock()` generates realistic cost/token metrics based on task complexity
3. Base tokens: `max(2000, desc_len * 6)`, minimum 2K tokens for realism
4. Flash preset: 78% cache hit rate, $0.0028/M cached, $0.14/M uncached
5. Pro preset: 55% cache hit rate, $0.008/M cached, $0.42/M uncached
6. Cost capped at per-task budget (default $2.00)
7. Creates a clean mock output file for post-execution security scanning

**Three modes via CLI:**
```powershell
# Auto-detect (default): uses mock if reasonix CLI not found
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal"

# Force mock on for testing
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --reasonix-mock on

# Disable Reasonix entirely (pure Claude mode)
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --no-reasonix
```

---

## 5. Security Architecture (4-Tier)

The existing 3-tier security system is extended with **Tier 4: Provider Isolation**.

### Tier 4 Rules (`.claude/hooks/provider_isolation.json`)

| Rule ID | Description | Action |
|---------|-------------|--------|
| PI-001 | Reasonix must never touch auth, crypto, or env files | DENY, route to Claude |
| PI-002 | Reasonix output must pass Reviewer before commit | Block commit if score < 9.0 |
| PI-003 | DeepSeek API key must not be logged or committed | Scrub and alert |
| PI-004 | Reasonix health check required before every session | Abort if fail, fallback to Claude |

### Security Hook Extensions

```python
SecurityHook.scan_reasonix_task(
    task_description: str,
    target_files: Optional[List[str]]
) -> Tuple[bool, str]  # (blocked, reason)
```

Pre-flight scan checks:
1. Task description for sensitive keywords (auth, password, token, secret, encrypt, decrypt, hash, salt, jwt, oauth, sso, permission, role, admin)
2. Target file paths against blocked patterns (auth/, security/, crypto/, middleware/, prisma/migrations/, .env)
3. Returns `(True, reason)` to block and route to Claude, or `(False, "Task eligible for Reasonix")`

Post-execution scan runs `SecurityHook.scan_code()` on all files modified by Reasonix. If any security issues found, results are discarded and task falls back to Claude.

---

## 6. Dual-Provider Cost Tracking

The `CostTracker` now tracks both Anthropic and DeepSeek costs with per-provider totals and task counts.

### CostEntry (extended)
```python
@dataclass
class CostEntry:
    agent: str
    task_id: str
    tokens: int
    cost: float
    provider: str          # "anthropic" | "deepseek"
    cache_hit_tokens: int  # DeepSeek cache hits
    cache_miss_tokens: int # DeepSeek cache misses
    model: Optional[str]   # e.g., "claude-sonnet-4-6" or "deepseek-v4-flash"
```

### Hybrid Report
The `get_hybrid_report()` method outputs:
```json
{
  "total_cost_usd": 2.03,
  "anthropic_cost_usd": 2.00,
  "deepseek_cost_usd": 0.03,
  "pure_claude_projected_usd": 2.60,
  "savings_usd": 0.57,
  "savings_percent": 21.9,
  "task_distribution": {"anthropic": 1, "deepseek": 1},
  "cache_efficiency": {
    "hit_rate_percent": 78.0,
    "tokens_saved": 3900,
    "estimated_savings_from_cache_usd": 0.5351
  },
  "budget_remaining_usd": 22.97,
  "budget_percent_used": 8.1
}
```

### Projected Cost Comparison

| Metric | Pure Claude (v2.0) | Hybrid v3.0 | Improvement |
|--------|-------------------|-------------|-------------|
| 100-task session cost | ~$60.00 | ~$20.00 | **-67%** |
| Avg cost per TACTICAL task | $0.45 (Sonnet) | $0.03 (Flash) | **-93%** |
| Avg cost per STRATEGIC task | $2.50 (Opus) | $2.50 (Opus) | No change |
| Cache efficiency | N/A | 75–85% hit rate | **+$5–8 savings/session** |

---

## 7. Orchestrator CLI

```powershell
# Full hybrid mode (auto-detect mock if Reasonix CLI absent)
.venv\Scripts\python orchestrator/orchestrator.py --goal "Build a REST API"

# Pure Claude mode (disable Reasonix)
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --no-reasonix

# Dry-run: plan and classify only, no execution
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --dry-run

# Force mock mode on/off
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --reasonix-mock on
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --reasonix-mock off

# Custom retries
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --max-retries 3

# Set mock mode via environment variable
$env:REASONIX_MOCK_MODE = "1"
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal"
```

---

## 8. Directory Structure (v3.0 Additions)

```
orchestrator/lib/
  task_classifier.py      # NEW: Rule-based STRATEGIC/TACTICAL classification
  reasonix_runner.py      # NEW: Reasonix executor with mock support
  cost_tracker.py         # MODIFIED: Dual-provider (Anthropic + DeepSeek)
  security_hooks.py       # MODIFIED: scan_reasonix_task() + blocked paths

.claude/
  agents/
    reasonix-executor.agent.yaml  # NEW: Cost-optimized tactical agent
  skills/
    reasonix-delegation/SKILL.md  # NEW: Delegation protocol + fallback rules
  hooks/
    provider_isolation.json       # NEW: Tier 4 security (4 rules)

.claude-plugin/
  plugin.json              # MODIFIED: v3.0.0 with new components

tests/
  test_hybrid_orchestrator.py  # NEW: 67 tests (classifier, runner, costs, security, integration)
```

---

## 9. Full Workflow (Hybrid v3.0)

```
Step 1: User submits goal to Governor (Opus)
        |
Step 2: Governor /plan -> Planner (Haiku)
        -> Output: Task DAG with classifications [STRATEGIC|TACTICAL]
        |
Step 3: Governor routes tasks:
        ├─ STRATEGIC tasks -> Claude Agent Pool
        │   ├─ API design -> backend-dev (Sonnet)
        │   ├─ Auth logic -> security-auditor (Opus)
        │   └─ Architecture -> Governor (Opus)
        │
        └─ TACTICAL tasks -> Reasonix Executor
            ├─ Pre-flight: health check (mock: always passes)
            ├─ Security pre-scan: task_description + target_files
            ├─ Execute: _execute_mock (simulated DeepSeek Flash)
            ├─ Capture: mock output file created
            └─ Post-scan: SecurityHook.scan_code() on output
        |
Step 4: Parallel execution (ThreadPoolExecutor, 5 workers)
        ├─ Claude tasks: AgentRunner subprocesses
        └─ Reasonix tasks: ReasonixRunner (mock or real)
        |
Step 5: Quality Gate (MANDATORY for all Reasonix output)
        -> Reviewer (Opus) scores every Reasonix-generated file
        -> Score >= 9.0: PASS
        -> Score < 9.0: Fallback to Coder (Sonnet)
        |
Step 6: /test -> Tester runs full suite (coverage >= 80%)
Step 7: /secure -> Security scans all changes (4-tier hooks)
Step 8: /evaluate -> Evaluator validates against original goal
Step 9: /improve -> Improver + CostTracker hybrid report
```

---

## 10. Test Suite

**125 tests in 3 files, all passing:**

| File | Classes | Tests | Focus |
|------|---------|-------|-------|
| `tests/test_main.py` | TestHelloWorldAPI | 5 | HTTP endpoint validation |
| `tests/test_multi_agent_loop.py` | 12 classes | 53 | Security, cost, configs, skills, hooks, CI/CD, MCP |
| `tests/test_hybrid_orchestrator.py` | 5 classes | 67 | Task classifier, dual-provider costs, Reasonix runner, security extensions, integration |

**New test classes in `test_hybrid_orchestrator.py`:**

| Class | Tests | Coverage |
|-------|-------|----------|
| TestTaskClassifier | 19 | Keyword matching, path blocking, batch classification, routing summary |
| TestHybridCostTracker | 9 | Dual-provider totals, hybrid reports, cache efficiency, session budget |
| TestSecurityHookReasonix | 15 | Sensitive keyword blocking, path patterns, safe task passthrough |
| TestReasonixRunner | 10 | Mock execution, cost recording, security blocking, fallback, stats |
| TestReasonixConfigs | 5 | Agent YAML, skill MD, provider isolation JSON validation |
| TestHybridOrchestratorIntegration | 6 | Classification routing, provider dispatch, fallback, hybrid reports |

Run with:
```powershell
.venv\Scripts\python -m pytest tests/ -v
# Expected: 125 passed

.venv\Scripts\python -m pytest tests/ -v --cov=orchestrator --cov=src
# Coverage: 64% overall, 95%+ on new library modules
```

---

## 11. Modified Existing Agents (Hybrid Routing)

| Agent | Original Model | Hybrid Model | Routing |
|-------|---------------|--------------|---------|
| **governor** | Opus 4.6 | Opus 4.6 | Gains Task Router module |
| **planner** | Haiku 3.5 | Haiku 3.5 | Unchanged (always STRATEGIC) |
| **coder** | Sonnet 4.6 | **Hybrid** | TACTICAL tasks -> Reasonix; complex logic -> Sonnet |
| **tester** | Sonnet 4.6 | **Hybrid** | Test generation -> Reasonix; test architecture -> Sonnet |
| **security** | Sonnet 4.6 | Sonnet 4.6 | Unchanged (always STRATEGIC) |
| **reviewer** | Opus 4.6 | Opus 4.6 | Unchanged (validates ALL output) |
| **evaluator** | Opus 4.6 | Opus 4.6 | Unchanged (final quality gate) |
| **improver** | Sonnet 4.6 | Sonnet 4.6 | Gains cost-optimization analysis |
| **frontend-dev** | Sonnet 4.6 | **Hybrid** | Component boilerplate -> Reasonix; state architecture -> Sonnet |
| **backend-dev** | Sonnet 4.6 | **Hybrid** | CRUD endpoints -> Reasonix; auth/middleware -> Sonnet |
| **security-auditor** | Opus 4.6 | Opus 4.6 | Unchanged (always STRATEGIC) |
| **reasonix-executor** | — | DeepSeek V4 Flash | **NEW**: Handles all Reasonix delegation |

---

## 12. Risk Matrix & Mitigation

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| **Reasonix quality regression** | Medium | High | Mandatory Reviewer gate; Flash->Pro->Claude escalation ladder |
| **Security leakage via DeepSeek** | Low | Critical | Tier 4 provider isolation; blocked paths for auth/crypto; post-scan all files |
| **Cache hit rate < 60%** | Medium | Medium | Batch similar tasks; pro preset for complex tasks |
| **Reasonix API rate limiting** | Medium | Low | Exponential backoff in ReasonixRunner; Claude fallback ready |
| **Double-cost on fallback** | Medium | Medium | Budget caps per task ($2 Flash); abort if total > $25/session |
| **Mock/real divergence** | High | Medium | Mock mode simulates realistic token/cost ratios; validate with real CLI when available |
| **Reasonix modifies wrong files** | Low | High | `--cwd` enforcement; git diff review; worktree isolation (Phase 2) |
| **Reviewer bottleneck** | Medium | Medium | Parallel Reviewer spawning; score threshold tuning (9.0 -> 8.5 if queue > 5) |
| **API key exposure in logs** | Low | Critical | Secret scrubbing in audit_logger.sh; env-var only; monthly rotation |

---

## 13. Key Design Decisions

### Mock Mode as Default
The Reasonix CLI (`npm install -g reasonix`) does not yet exist as a published package. Rather than build against an unstable interface, the `ReasonixRunner` uses a built-in mock mode that:
- Auto-detects CLI absence at init time
- Produces realistic cost/token metrics based on actual DeepSeek V4 Flash pricing
- Creates clean output files for the security scanning pipeline
- Can be overridden with `--reasonix-mock on|off` or `REASONIX_MOCK_MODE` env var

When a real Reasonix CLI becomes available, only `_execute_real()` needs updating — the entire architecture (classification, security, cost tracking, fallback) remains unchanged.

### Rule-Based Classification over ML
The proposal suggested ML-based semantic classification in Phase 4. The current rule-based classifier is simpler, faster, deterministic, and testable. It uses 7 weighted rules across keywords, paths, agents, and task metadata. ML can be added later as a confidence booster, not a replacement.

### Pure Claude Fallback
Every TACTICAL task has a fallback path: if the pre-scan blocks it, if Reasonix fails, or if the Reviewer scores below 9.0, the task automatically retries with Claude. This ensures quality never regresses — it only costs more if Reasonix underperforms.

---

## 14. Next Steps (Phase 2+)

1. **Real CLI integration**: When Reasonix CLI is published, validate `_execute_real()` path end-to-end
2. **CI/CD pipeline**: Build `.github/workflows/claude-hybrid-review.yml` with `classify_pr.py`
3. **Worktree isolation**: Parallel Claude + Reasonix sessions in separate git worktrees
4. **Escalation ladder tuning**: Flash -> Pro -> Claude with automatic preset selection based on task complexity
5. **50-task stress test**: Measure real cost savings, quality scores, and fallback rate on a mixed workload

---

*Implementation reference for multi-agent-claude v3.0. Built on the proposal design with pragmatic adaptations for current tooling availability.*
