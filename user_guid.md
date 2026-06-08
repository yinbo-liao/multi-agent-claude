# Multi-Agent Claude Code System — User Guide

**Version:** 4.0.0 | **Updated:** 2026-06-09

---

## What Problems This Solves

### Single-Agent Limitations
| Problem | How Multi-Agent Fixes It |
|---------|--------------------------|
| **Context overload** — one Claude session can't hold an entire codebase | Subagents have isolated context windows, each focused on its domain (frontend, backend, security) |
| **No specialization** — one model can't be expert at everything | 12 specialized agents: Planner (Haiku), Coder (Sonnet/DeepSeek), Reviewer (Opus), Security Auditor (Opus), etc. |
| **Sequential bottleneck** — tasks run one at a time | Agent Teams run up to 5 agents in parallel (e.g., frontend + backend + security audit simultaneously) |
| **No safety net** — no automated review before code lands | 4-tier security hooks (Command/Prompt/Agent/Provider Isolation) block dangerous operations before execution |
| **Quality drift** — inconsistent standards across sessions | CLAUDE.md constitution + skill references enforce the same rules every session |
| **Cost unpredictability** — no caps, models waste budget | Per-agent cost caps ($0.50-$8.00), 3-category hybrid routing (TACTICAL -> DeepSeek at 1/20th Claude cost) |
| **Pure Claude is expensive** — every task pays premium rates | 58-67% cost reduction: boilerplate, tests, refactoring run on DeepSeek V4 Flash ($0.03/task vs $0.45) |
| **No spec-driven development** — tasks are ad-hoc, no single source of truth | OpenSpec Engine generates structured YAML specs that drive implementation, gates, and validation |
| **No automated quality gates** — human must manually verify every change | 18 automated gates across 5 categories (quality, testing, security, performance, database) |
| **No continuous improvement** — same mistakes repeat across sessions | Memory & Feedback Loop detects failure patterns, auto-suggests template/prompt improvements |

### Use Cases
- **Full-stack web applications** — React frontend + FastAPI/Express backend + PostgreSQL with coordinated agents
- **API development** — OpenAPI 3.0 endpoints with JWT auth, rate limiting, Zod validation, full test coverage
- **Database migrations** — Safe schema changes with dry-run, impact analysis, rollback planning
- **Security audits** — OWASP Top 10 scanning, secret detection, dependency CVE checks, compliance validation
- **Legacy refactoring** — Multiple agents analyze different modules in parallel, security auditor guards against regressions
- **PR review automation** — GitHub Actions hybrid CI/CD runs classification + quality + security gates on every PR
- **Team onboarding** — Single-command plugin install gives every developer the same AI team with identical rules
- **Spec-driven development** — OpenSpec YAML specs drive implementation, gates validate compliance, memory tracks patterns

---

## Hardware Requirements

### Minimum (for single-session use, no Agent Teams)
| Component | Requirement | Notes |
|-----------|-------------|-------|
| **CPU** | 2 cores, 2.0 GHz | Claude Code CLI is lightweight; heavy lifting is API-side |
| **RAM** | 4 GB | For the CLI process + local dev server + test runner |
| **Disk** | 500 MB free | For `.venv/`, dependencies, and audit logs |
| **Network** | 1 Mbps stable internet | All model inference happens via API |
| **OS** | Windows 10+, macOS 12+, Ubuntu 20.04+ | Claude Code CLI supports all three |
| **Node.js** | 18+ | Required by Claude Code CLI and MCP servers |
| **Python** | 3.11+ | For the orchestrator fallback and FastAPI apps |

### Recommended (for Agent Teams, 5 concurrent agents)
| Component | Requirement | Notes |
|-----------|-------------|-------|
| **CPU** | 4 cores, 3.0 GHz | Parallel subprocess spawn for each teammate |
| **RAM** | 8 GB | Each tmux/shell pane + dev server + test runner |
| **Disk** | 2 GB free | For `.claude/` configs, plugin assets, audit logs, spec files, memory data |
| **Network** | 5 Mbps stable internet | 5 concurrent API streams |
| **Terminal** | tmux 3.3+ or iTerm2 | Required for Agent Teams split-pane UI |
| **GPU** | Not required | All model inference is cloud-side |

### API Costs (per task, estimated)
| Agent | Model | Input (1K tokens) | Output (1K tokens) | Typical Task Cost |
|-------|-------|-------------------|--------------------|-------------------|
| Planner | Haiku 3.5 | $0.0008 | $0.004 | ~$0.10 |
| Coder (STRATEGIC) | Sonnet 4.6 | $0.003 | $0.015 | ~$0.30-0.80 |
| Coder (TACTICAL) | DeepSeek V4 Flash | $0.00014 | $0.00028 | ~$0.01-0.05 |
| Coder (REASONING) | Resonix Reasoner | $0.015 | $0.060 | ~$0.50-1.50 |
| Tester (STRATEGIC) | Sonnet 4.6 | $0.003 | $0.015 | ~$0.15-0.40 |
| Tester (TACTICAL) | DeepSeek V4 Flash | $0.00014 | $0.00028 | ~$0.01-0.03 |
| Security | Sonnet 4.6 | $0.003 | $0.015 | ~$0.10-0.30 |
| Reviewer | Opus 4.6 | $0.015 | $0.075 | ~$1.00-3.00 |
| Evaluator | Opus 4.6 | $0.015 | $0.075 | ~$0.50-2.00 |
| Reasonix Executor | DeepSeek V4 Flash | $0.00014 | $0.00028 | ~$0.01-0.05 |

**Session budget:** $25.00 max. Hybrid mode cuts typical full feature cost by 58-67%.

---

## What This Is

This project transforms Claude Code into a **multi-agent software engineering team** with hybrid cost optimization and spec-driven development. Instead of one Claude doing everything, a Governor agent coordinates 12 specialist agents with 5 supplemental subsystems:

```
You (Human)
  │
  ▼
Governor Agent (Opus)           ← You talk to this one
  │
  ├── OpenSpec Engine           ← Structured YAML specs drive everything
  ├── Task Classifier (3-way)   ← STRATEGIC / TACTICAL / REASONING routing
  ├── Quality Gate System       ← 18 automated gates across 5 categories
  ├── Memory & Feedback Loop    ← Pattern detection + auto-improvement
  └── Sub-Agent CLI             ← Unified model-agnostic bridge

Agent Specialists:
  ├── /plan    → Planner (Haiku)         — Task decomposition + classification
  ├── /code    → Coder (Sonnet/DeepSeek) — Hybrid implementation (TDD)
  ├── /test    → Tester (Sonnet/DeepSeek) — Hybrid validation + coverage
  ├── /secure  → Security (Sonnet)       — Command/code scanning
  ├── /review  → Reviewer (Opus)         — Code quality review (all output)
  ├── /evaluate → Evaluator (Opus)       — Goal validation
  └── /improve → Improver (Sonnet)       — Retrospective + cost analysis

Web-Dev Specialist Agents:
  ├── frontend-dev (Sonnet/DeepSeek) — React 18 + TypeScript + Tailwind + WCAG 2.1 AA
  ├── backend-dev (Sonnet/DeepSeek)  — FastAPI/Express + Prisma + OpenAPI 3.0 + Zod
  └── security-auditor (Opus)        — OWASP Top 10 + secrets + CVE + compliance

Runtime Infrastructure:
  ├── Provider Adapters    — DeepSeek / Anthropic / Resonix with retry + health checks
  ├── Escalation Ladder    — Flash → Pro → Claude → Reasoning chain
  ├── Worktree Isolation   — Parallel provider sessions in isolated git worktrees
  └── Telemetry + Cost     — Real-time metrics + git notes-based cost attribution
```

---

## Prerequisites

```powershell
# 1. Enable Agent Teams (required for multi-agent mode)
$env:CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS = "1"

# 2. Activate the virtual environment
.venv\Scripts\Activate.ps1

# 3. Verify dependencies are installed and all tests pass
.venv\Scripts\python -m pytest tests/ -v -k "not coverage_gate_imports"
# Expected: 345 passed

# 4. (Optional) Set permanent environment variable
setx CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS "1"
```

---

## How to Use — Four Paths

### Path 1: Slash Commands (Interactive, Recommended)

The primary workflow. You stay in control via slash commands; the Governor coordinates agents.

```
Step 1:  /plan "Add rate limiting to the API"
         → Planner outputs structured tasks with dependencies, costs, and classifications
         → You review and approve

Step 2:  /code T1     → Coder writes tests, then implements (TDD)
Step 3:  /test        → Tester runs suite, confirms >= 80% coverage
Step 4:  /secure      → Security scans for vulnerabilities
Step 5:  /review      → Reviewer scores code quality (must pass)
Step 6:  /evaluate    → Evaluator validates against original goal
Step 7:  /improve     → Improver analyzes session, updates rules

Result: Production-ready code with tests, security clearance, quality review,
        and memory feedback for continuous improvement.
```

### Path 2: Spec-Driven Development (OpenSpec YAML)

Define your feature as a structured OpenSpec YAML, and let the system generate all tasks automatically:

```powershell
# 1. Create a spec from a template
Copy-Item specs\templates\api-endpoint.yaml specs\FEAT-001.yaml
# Edit FEAT-001.yaml with your feature details

# 2. Validate the spec
.venv\Scripts\python -c "from orchestrator.lib.openspec_validator import OpenSpecValidator; v=OpenSpecValidator(); ok,msg=v.quick_check('specs/FEAT-001.yaml'); print(msg)"

# 3. Generate tasks from the spec
.venv\Scripts\python -c "
from orchestrator.lib.spec_to_tasks import SpecToTasks
gen = SpecToTasks()
tasks = gen.generate_from_spec('specs/FEAT-001.yaml')
for t in tasks:
    print(f'{t[\"id\"]}: {t[\"classification\"]} -> {t[\"provider\"]} - {t[\"description\"][:80]}')
"

# 4. Execute with the orchestrator
.venv\Scripts\python orchestrator/orchestrator.py --goal "Implement FEAT-001 from spec"
```

### Path 3: Python Orchestrator (Headless / CI)

When Agent Teams is unavailable or for automated pipelines:

```powershell
# Full hybrid mode (auto-detects mock if Reasonix CLI absent)
.venv\Scripts\python orchestrator/orchestrator.py --goal "Build a REST API with rate limiting"

# Pure Claude mode (disable Reasonix)
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --no-reasonix

# Dry run — plan + classify only, no execution
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --dry-run

# Force mock mode on/off
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --reasonix-mock on

# With custom retry limit
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --max-retries 3
```

The orchestrator classifies tasks as STRATEGIC (Claude), TACTICAL (DeepSeek), or REASONING (Resonix), executes them in parallel, runs 18 quality gates, and generates a hybrid savings report with memory feedback.

### Path 4: Plugin Distribution (Team Onboarding)

```powershell
# From local directory
claude --plugin-dir H:\multi-agent-claude

# Full parallel orchestration enable
$env:CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS = "1"

# If published to GitHub
/plugin install multi-agent-claude-system@your-org

# Verify
/agents     # Lists 12 installed agents
/skills     # Lists 12 installed skills
```

---

## Skill Reference

### Core Development Loop

| Skill | When | Model | Key Rule |
|-------|------|-------|----------|
| `/plan` | New goal/feature | Haiku | Read-only, output JSON task DAG |
| `/code` | Implementation | Sonnet | TDD first, return complete files, no TODO |
| `/test` | After code | Sonnet | Coverage >= 80%, deterministic tests |
| `/secure` | Before deploy, on demand | Sonnet | Block dangerous patterns, scan for secrets |
| `/review` | After tests pass | Opus | Score >= 9/10 required, every issue has fix |
| `/evaluate` | All tasks done | Opus | Validate against original goal, APPROVE/REJECT |
| `/improve` | After session | Sonnet | Update CLAUDE.md + skill refs + memory feedback |
| `/reasonix-delegation` | TACTICAL tasks | Sonnet | Pre-flight, delegate to DeepSeek, quality gate, fallback |

### Web Development Specialists

| Skill | When | Model | Key Rule |
|-------|------|-------|----------|
| `api-design` | Creating REST endpoints | Sonnet | OpenAPI 3.0 + JWT + rate limiting + Zod + UUIDs |
| `db-migration` | Schema changes | Sonnet | Dry-run first, rollback plan, zero-downtime |
| `security-scan` | Full security audit | Opus | OWASP Top 10 + secrets + CVEs + JSON report |

### `/plan` — Decompose Goals Into Tasks

**When to use:** You have a new feature, bug fix, or goal. Before any code is written.

**What it does:**
- Reads project context (CLAUDE.md, existing code, past plans)
- Breaks the goal into 3-8 atomic tasks with dependencies
- Classifies each task as STRATEGIC, TACTICAL, or REASONING
- Assigns each task to the right agent type (coder, tester, reviewer, security)
- Outputs a JSON task list with acceptance criteria, complexity scores, and cost estimates

**Example:**
```
/plan "Add rate limiting to the hello world API"
```

**Output:** A structured plan showing which tasks are parallelizable, estimated costs, classification breakdown, and the dependency graph. The Governor presents this for your approval before anything executes.

### `/code` — Implement the Plan

**When to use:** After you approve a plan generated by `/plan`.

**What it does:**
- Reads the task specification from the planner
- Routes TACTICAL tasks to DeepSeek Flash (~$0.03), STRATEGIC to Claude (~$0.45)
- Writes tests first (TDD red phase)
- Implements minimal code to pass tests (green phase)
- Refactors for clarity (refactor phase)
- Runs static analysis (linting, type checking)
- Self-reviews for security issues before marking done

**Example:**
```
/code T1  # Implement task T1 from the plan
```

**Rules:** Returns complete files, never partial snippets. No TODO/FIXME. Max 3 attempts per task, then escalates.

### `/test` — Validate + Measure Coverage

**When to use:** After code is written. Can also be invoked standalone to check existing coverage.

**What it does:**
- Runs the test suite with `pytest --cov`
- Checks coverage >= 80% target
- Reports failures with file, line number, and suggested fixes

### `/secure` — Security Vulnerability Scan

**When to use:** After code is written, before deployment, or whenever you want a security check.

**What it does:**
- Scans Bash commands for dangerous patterns (`rm -rf /`, `DROP DATABASE`, `curl | sh`, `sudo`, `chmod 777`)
- Scans code for injection vectors (SQL, command, path traversal, eval)
- Detects hardcoded secrets (passwords, API keys, tokens)
- Enforces resource limits and cost budgets
- Tier 4 Provider Isolation: blocks DeepSeek from auth/, crypto/, .env, middleware/

### `/review` — Code Quality Review

**When to use:** After tests pass. The final quality gate before evaluation.

**What it does:**
- Runs linters with strict config (score >= 9/10 required)
- Checks cyclomatic complexity, code duplication
- Reviews naming, documentation, error handling
- Outputs a scored JSON report with categorized issues

### `/evaluate` — Goal Validation

**When to use:** After all tasks are complete. The final decision gate.

**Decision matrix:**
| Criteria Met | Tests Pass | Security Clear | Result |
|-------------|-----------|----------------|--------|
| 100% | Yes | Yes | APPROVE |
| >= 80% | Yes | Yes | CONDITIONAL PASS |
| < 80% or any no | — | — | REJECT |

### `/improve` — Retrospective + Continuous Improvement

**When to use:** After success or failure. Keeps the system learning.

**What it does:**
- Reads execution logs to find failure patterns (3+ occurrences)
- Analyzes agent performance (cost efficiency, gate pass rates, degradation)
- Suggests spec template updates, prompt refinements, and gate threshold adjustments
- Auto-applies improvements when same pattern appears 5+ times
- Updates CLAUDE.md with new constraints
- Stores audit log of all improvements

---

## OpenSpec Engine (Layer 1)

The OpenSpec Engine generates structured YAML specifications that serve as the single source of truth for all implementation. Every feature is defined as an OpenSpec document with six mandatory sections:

```yaml
# specs/FEAT-001.yaml
meta:
  id: "FEAT-001"
  title: "Feature Title"
  version: "1.0.0"
  status: "draft"  # draft | approved | implemented | deprecated

functional:
  user_stories: [...]       # Acceptance criteria for each story
  api_endpoints: [...]      # Full request/response schemas
  database_changes: [...]   # Migration operations + index strategy
  frontend_components: [...] # Props, state, accessibility

non_functional:
  performance: [...]        # Measurable targets with < >= operators
  security: [...]           # Requirements with verification methods
  maintainability: [...]    # Coverage, complexity standards

error_scenarios: [...]      # Every error has handling + test strategy
```

**Available templates:**
| Template | For |
|----------|-----|
| `specs/templates/api-endpoint.yaml` | REST API endpoint specifications |
| `specs/templates/db-schema.yaml` | Database migration specifications |
| `specs/templates/react-component.yaml` | React component specifications |
| `specs/templates/nextjs-page.yaml` | Next.js App Router page specifications |

**Spec validation:** `python .claude/gates/spec_validation_gate.py`

---

## Quality Gate System (Layer 2)

18 automated gates across 5 categories run before any code can proceed:

| Category | Gates | Key Checks |
|----------|-------|------------|
| **Quality (A)** | 8 gates | mypy strict, ruff lint, ruff format, radon complexity, tsc --noEmit, eslint, prettier |
| **Testing (B)** | 3 gates | Backend coverage >= 85%, test pass rate 100%, frontend coverage >= 80% |
| **Security (C)** | 3 gates | bandit scan, safety dependency audit, secret detection |
| **Performance (D)** | 2 gates | Bundle size < 200KB gzipped, import cost <= 50KB |
| **Database (E)** | 2 gates | Migration reversibility, migration integrity check |
| **Spec (S)** | 1 gate | OpenSpec schema validation |

**Running gates:**

```powershell
# Run all gates
.venv\Scripts\python -c "from orchestrator.lib.gate_runner import GateRunner; r=GateRunner(); report=r.run_all(); print(f'{report.summary[\"passed\"]}/{report.summary[\"total\"]} passed')"

# Run specific category
.venv\Scripts\python -c "from orchestrator.lib.gate_runner import GateRunner; r=GateRunner(); report=r.run_category('security'); print(f'Security: {report.summary[\"passed\"]}/{report.summary[\"total\"]} passed')"

# Quick gate check
.venv\Scripts\python -c "from orchestrator.lib.gate_runner import quick_gate_check; print(quick_gate_check('all'))"
```

Gates are **non-negotiable** — failure blocks progression. Security gates fail fast (stop on first issue).

---

## Task Classification (3-Category)

Every task is classified into one of three categories for optimal model routing:

| Classification | Provider | Model | Example Tasks |
|---------------|----------|-------|---------------|
| **STRATEGIC** | Anthropic | Claude Opus/Sonnet | Auth, security, architecture, code review, payments |
| **TACTICAL** | DeepSeek | Flash/Pro | Implementation, testing, refactoring, boilerplate, CRUD |
| **REASONING** | Resonix | Reasoner V2 | Spec generation, NFR analysis, trade-off evaluation, architecture design |

**Complexity scoring** (0.0–1.0) factors in:
- Description length (longer = more complex)
- Number of target files
- Domain-specific terminology (distributed, transactions, consensus, etc.)
- Cross-cutting concerns (migration, multi-tenant, rate limiting, etc.)

Higher complexity tasks get routed to more capable (and more expensive) models.

---

## Memory & Feedback Loop (Layer 3)

The system continuously learns from execution data:

**Pattern Detection:** When the same gate fails 3+ times, a pattern is flagged. At 5+ failures, auto-improvement triggers.

**Agent Performance Tracking:** Per-agent metrics tracked across sessions:
- Tasks completed/failed
- Cost per task (USD)
- Gate pass rate (%)
- Efficiency (tasks per dollar)

**Auto-Improvement:** When patterns are detected:
- Template updates suggested for recurring spec issues
- Prompt refinements for agent instruction gaps
- Gate threshold adjustments proposed if too strict
- Full audit log of all improvements in `.claude/memory/improvement-log.json`

**Trend Analysis:** Gate pass rates analyzed over 7-day windows — detects improving, stable, or degrading trends.

---

## Enhanced Security (4-Tier Hooks)

| Tier | Handler | What It Catches | Example |
|------|---------|-----------------|---------|
| **Command** | Bash script | Pattern-matched dangerous commands | `rm -rf /`, `DROP DATABASE`, `curl \| sh`, `chmod 777` |
| **Prompt** | LLM review | Semantic analysis of file operations | Editing auth/payment/infrastructure files |
| **Agent** | security-auditor | Deep code scan | Hardcoded secrets, SQL injection, XSS, OWASP Top 10 |
| **Provider Isolation** | reasonix-executor guard | Blocks DeepSeek from sensitive paths | auth/, crypto/, .env, prisma/migrations/ |

**Protected paths** — blocked from writes: `/etc`, `~/.ssh`, `.env.production`, `prisma/migrations`

**Production guard** — if `NODE_ENV=production`, all destructive commands are blocked automatically.

**Provider isolation** — DeepSeek tasks are blocked from touching auth, security, crypto, middleware, env, and migration files. All DeepSeek output must pass Reviewer (Opus) quality gate (score >= 9/10).

---

## Provider Infrastructure (Phase 6)

### Provider Adapters

Unified API for three model providers with automatic retry and health checks:

```python
from orchestrator.lib.provider_adapters import ProviderFactory

# Create adapters (reads API keys from environment)
deepseek = ProviderFactory.create("deepseek")       # DEEPSEEK_API_KEY
claude = ProviderFactory.create("anthropic")         # ANTHROPIC_API_KEY
resonix = ProviderFactory.create("resonix")          # RESONIX_API_KEY

# Chat with any provider
response = deepseek.chat([
    {"role": "system", "content": "You are a Python expert."},
    {"role": "user", "content": "Write a FastAPI endpoint."},
])
print(f"Cost: ${response.cost_usd:.4f}, Latency: {response.latency_ms}ms")
```

### Escalation Ladder (Flash → Pro → Claude → Reasoning)

When a TACTICAL task fails at one tier, it automatically escalates:

```
FLASH (DeepSeek, $0.14/M, ~$0.03/task)
  └── FAIL → PRO (DeepSeek, $0.42/M)
      └── FAIL → CLAUDE (Anthropic, $3-15/M)
          └── FAIL → REASONING (Resonix, $15-60/M)
              └── Return best result or error
```

Preset selection is automatic based on classification and complexity:
- STRATEGIC → starts at CLAUDE
- TACTICAL + low complexity → starts at FLASH
- TACTICAL + high complexity → starts at PRO
- REASONING → starts at REASONING

### Worktree Isolation

Parallel provider sessions run in isolated git worktrees to prevent file conflicts:

```python
from orchestrator.lib.worktree_isolator import WorktreeIsolator

isolator = WorktreeIsolator()
deepseek_path = isolator.create("deepseek", task_id="T-001")
claude_path = isolator.create("anthropic", task_id="T-002")
# ... execute in parallel ...

# Cleanup when done
isolator.cleanup_all()
```

### Telemetry & Cost Attribution

Real-time telemetry and per-commit cost tracking:

```python
from orchestrator.lib.telemetry import TelemetryCollector, CostAttributor

# Track every API call
telemetry = TelemetryCollector()
telemetry.record("deepseek", response, task_id="T-001", classification="TACTICAL")

# Get live stats
stats = telemetry.get_session_stats()
print(f"Total cost: ${stats['cost']['total_usd']:.4f}")
print(f"Cache hit rate: {stats['cache']['hit_rate']}%")

# Attribute costs to git commits
attributor = CostAttributor()
attributor.tag_commit("FEAT-001", {"cost_usd": 0.15, "tokens": 5000})
```

---

## Sub-Agent CLI

A unified command-line bridge between Claude Code and the multi-model backend:

```powershell
# Generate spec from feature description
python tools/subagent/subagent.py spec features/new-feature.md --output specs/FEAT-001.yaml

# Generate implementation code from spec
python tools/subagent/subagent.py code specs/FEAT-001.yaml backend --output-dir backend/src

# Run quality gates
python tools/subagent/subagent.py gate all --target backend

# Manage task lifecycle
python tools/subagent/subagent.py task create --id FEAT-001 --title "Feature name"
python tools/subagent/subagent.py task status --id FEAT-001

# Review code
python tools/subagent/subagent.py review backend/src/api/file.py

# Show configuration
python tools/subagent/subagent.py config
```

---

## Agent Teams (Experimental)

### Enabling
```powershell
$env:CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS = "1"
```

### Concurrency
Up to 5 agents can run in parallel. The planner identifies parallelizable tasks, and the Governor dispatches them simultaneously.

### Model Strategy
| Agent | Model | Why |
|-------|-------|-----|
| Planner | Haiku 3.5 | Fast, cheap task decomposition ($0.10/task) |
| Coder | Sonnet 4.6 / DeepSeek Flash | Hybrid: STRATEGIC -> Sonnet, TACTICAL -> DeepSeek |
| Tester | Sonnet 4.6 / DeepSeek Flash | Hybrid: test architecture -> Sonnet, test generation -> DeepSeek |
| Security | Sonnet 4.6 | Pattern matching, moderate usage |
| Reviewer | Opus 4.6 | Deep analysis, worth the premium |
| Evaluator | Opus 4.6 | Critical decision, needs best judgment |
| Improver | Sonnet 4.6 | Analysis + writing + cost optimization + memory feedback |
| Reasonix Executor | DeepSeek V4 Flash | Cost-optimized tactical execution ($0.03/task) |
| Frontend-dev | Sonnet 4.6 / DeepSeek Flash | Hybrid: state architecture -> Sonnet, components -> DeepSeek |
| Backend-dev | Sonnet 4.6 / DeepSeek Flash | Hybrid: auth/middleware -> Sonnet, CRUD -> DeepSeek |
| Security-auditor | Opus 4.6 | OWASP Top 10, compliance, deep scan |

---

## Running the Hello World API

```powershell
# Start the server
.venv\Scripts\python -m uvicorn src.main:app --host 127.0.0.1 --port 8000

# In another terminal:
curl http://127.0.0.1:8000/hello
curl "http://127.0.0.1:8000/hello?name=Claude"

# Interactive docs: http://127.0.0.1:8000/docs
```

---

## Quick Reference

```powershell
# Test Suite
.venv\Scripts\python -m pytest tests/ -v                                    # Run all 345 tests
.venv\Scripts\python -m pytest tests/ -v --cov=orchestrator --cov=src       # With coverage
.venv\Scripts\python -m pytest tests/test_stress_50.py -v -s                # 50-task stress test

# Dev Server
.venv\Scripts\python -m uvicorn src.main:app --reload                       # Hot reload dev server

# Orchestrator
.venv\Scripts\python orchestrator/orchestrator.py --goal "..."              # Full hybrid mode
.venv\Scripts\python orchestrator/orchestrator.py --goal "..." --no-reasonix # Pure Claude
.venv\Scripts\python orchestrator/orchestrator.py --goal "..." --dry-run    # Plan + classify only

# OpenSpec
.venv\Scripts\python -c "from orchestrator.lib.openspec_validator import OpenSpecValidator; v=OpenSpecValidator(); ok,msg=v.quick_check('specs/FEAT-001.yaml'); print(msg)"

# Quality Gates
.venv\Scripts\python -c "from orchestrator.lib.gate_runner import GateRunner; r=GateRunner(); print(r.run_all().summary)"

# Sub-Agent CLI
python tools/subagent/subagent.py gate all                                  # Run all gates
python tools/subagent/subagent.py config                                    # Show configuration

# Memory & Feedback
.venv\Scripts\python -c "from orchestrator.lib.gate_history import GateHistoryAnalyzer; print(GateHistoryAnalyzer().get_health_report())"
.venv\Scripts\python -c "from orchestrator.lib.auto_improver import AutoImprover; print(AutoImprover().analyze())"
```

---

## CI/CD Integration

Two GitHub Actions workflows:

### `claude-review.yml` (Legacy)
Basic PR review: test suite + security audit + quality check + PR comment.

### `claude-hybrid-review.yml` (v4.0)
Full hybrid pipeline with 7 jobs:

1. **classify-pr** — Classifies changed files as STRATEGIC/TACTICAL/REASONING, estimates cost
2. **quality-gates** — Parallel backend + frontend quality gates
3. **test-gates** — pytest with coverage, testing gate validation
4. **security-gates** — bandit + safety + secret detection
5. **spec-validation** — OpenSpec schema validation
6. **memory-feedback** — Gate history analysis + auto-improvement suggestions
7. **post-summary** — PR comment with classification, gate status, cost estimate, merge readiness

Requires `ANTHROPIC_API_KEY`, `DEEPSEEK_API_KEY`, `RESONIX_API_KEY` in repository secrets.

---

## MCP Servers

Configured in `.mcp.json`:

| Server | Purpose | Status |
|--------|---------|--------|
| `filesystem` | File operations within project | Active |
| `memory` | Persistent knowledge across sessions | Active |
| `github` | PR reviews, issue management | Configured |
| `postgres` | Schema exploration, query testing | Configured |
| `puppeteer` | Browser automation, screenshots | Configured |
| `brave-search` | Real-time web research | Configured |
| `context7` | Documentation accuracy checks | Configured |

---

## Installing in Another Project

Three methods, from quickest to most portable:

### 1. Copy `.claude/` Directory (Quickest)

```powershell
Copy-Item -Recurse .claude\ C:\path\to\other-project\.claude\
Copy-Item CLAUDE.md C:\path\to\other-project\
Copy-Item .claude-plugin\ C:\path\to\other-project\.claude-plugin\
Copy-Item .mcp.json C:\path\to\other-project\
Copy-Item requirements.txt C:\path\to\other-project\
Copy-Item -Recurse specs\ C:\path\to\other-project\specs\
Copy-Item -Recurse tools\ C:\path\to\other-project\tools\
Copy-Item -Recurse orchestrator\ C:\path\to\other-project\orchestrator\
```

### 2. Plugin Manifest (Team Distribution)

```powershell
claude --plugin-dir H:\multi-agent-claude
# Or if published to GitHub:
/plugin install multi-agent-claude-system@your-org
```

### 3. Full Bootstrap for New Project

```powershell
# Copy skeleton
Copy-Item -Recurse H:\multi-agent-claude\.claude\ .\.claude\
Copy-Item H:\multi-agent-claude\CLAUDE.md .\
Copy-Item H:\multi-agent-claude\.claude-plugin\ .\.claude-plugin\
Copy-Item H:\multi-agent-claude\.mcp.json .\
Copy-Item H:\multi-agent-claude\requirements.txt .\
Copy-Item -Recurse H:\multi-agent-claude\specs\ .\specs\
Copy-Item -Recurse H:\multi-agent-claude\tools\ .\tools\
Copy-Item -Recurse H:\multi-agent-claude\orchestrator\ .\orchestrator\

# Setup venv
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt

# Enable Agent Teams
$env:CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS = "1"

# Start using
claude /plan "Describe your first goal"
```

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| "Agent Teams not available" | `$env:CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS = "1"` |
| Tests fail after implementation | Run `/test` for detailed failure report, then `/code` the failing task |
| Security scan blocks legitimate command | Report to Governor — false positives escalate to human |
| Cost budget exceeded | Governor alerts — approve override or reduce scope |
| Planner output is ambiguous | Answer the clarifying questions, or rephrase the goal |
| `import yaml` error in orchestrator | Run `pip install pyyaml` (included in requirements.txt) |
| Deadlock detected (circular deps) | Planner created tasks that depend on each other — re-run `/plan` |
| Coverage < 80% | Tester generates additional tests for uncovered lines |
| Unicode errors reading YAML files on Windows | Use UTF-8 encoding; all project files are UTF-8 |
| Gate runner times out | Increase timeout in `.claude/config/gates.yaml` for the failing gate |
| Memory files corrupted | Delete `.claude/memory/gate-history.json` — recreated on next run |
| Provider adapter returns error | Check API key env vars (DEEPSEEK_API_KEY, ANTHROPIC_API_KEY, RESONIX_API_KEY) |
| Worktree creation fails | Fallback directory isolation used automatically when git unavailable |

---

## Files Reference

### Core Configuration
| File | Purpose |
|------|---------|
| `CLAUDE.md` | Project constitution — loaded at every session start |
| `user_guid.md` | This file — comprehensive user documentation |
| `multi-agent-claude-reasonix-integration.md` | Hybrid architecture design + implementation reference |
| `MULTI_MODEL_SUBAGENT_GUIDE.md` | Multi-model sub-agent plugin system reference guide |
| `.mcp.json` | 7 MCP server configurations |
| `.claude-plugin/plugin.json` | v4.0.0 plugin manifest for distribution |
| `requirements.txt` | Python dependencies |

### Agent & Skill Definitions
| File | Purpose |
|------|---------|
| `.claude/skills/*/SKILL.md` | 12 skill definitions (10 core + security-scan + reasonix-delegation) |
| `.claude/agents/*.agent.yaml` | 12 agent runtime configs (8 core + 3 web-dev + reasonix-executor) |
| `.claude/hooks/*.json` | 4-tier security hooks (Command/Prompt/Agent/Provider Isolation) |
| `.claude/hooks/*.sh` | Security firewall, audit logger, subagent validator scripts |

### Specification & Templates
| File | Purpose |
|------|---------|
| `specs/templates/api-endpoint.yaml` | API endpoint OpenSpec template |
| `specs/templates/db-schema.yaml` | Database migration OpenSpec template |
| `specs/templates/react-component.yaml` | React component OpenSpec template |
| `specs/templates/nextjs-page.yaml` | Next.js page OpenSpec template |

### Quality Gates
| File | Purpose |
|------|---------|
| `.claude/config/gates.yaml` | 18 gate definitions with thresholds and fix suggestions |
| `.claude/config/subagent.yaml` | Sub-Agent CLI model routing configuration |
| `.claude/gates/coverage_gate.py` | Backend test coverage validation |
| `.claude/gates/spec_validation_gate.py` | OpenSpec schema validation |
| `.claude/gates/security_gate.py` | bandit + safety security scan |
| `.claude/gates/migration_safety_gate.py` | Alembic reversibility check |

### Memory & Feedback
| File | Purpose |
|------|---------|
| `.claude/memory/project-context.json` | Project metadata, NFRs, cost limits |
| `.claude/memory/gate-history.json` | Gate execution log + pattern detection |
| `.claude/memory/agent-performance.json` | Per-agent metrics across sessions |
| `.claude/memory/cost-tracking.json` | Dual-provider cost attribution |

### Orchestrator Library
| File | Purpose |
|------|---------|
| `orchestrator/orchestrator.py` | Hybrid Python orchestrator (Claude + DeepSeek + Resonix) |
| `orchestrator/lib/task_classifier.py` | 3-category classification (STRATEGIC/TACTICAL/REASONING) |
| `orchestrator/lib/cost_tracker.py` | Dual-provider cost tracking (Anthropic + DeepSeek) |
| `orchestrator/lib/security_hooks.py` | Security scanning + Reasonix task eligibility |
| `orchestrator/lib/reasonix_runner.py` | Reasonix executor with mock mode |
| `orchestrator/lib/agent_runner.py` | AgentConfig dataclass + YAML loader |
| `orchestrator/lib/openspec_validator.py` | OpenSpec YAML schema validator |
| `orchestrator/lib/gate_runner.py` | Central gate execution engine |
| `orchestrator/lib/spec_to_tasks.py` | OpenSpec-to-task generator with auto-classification |
| `orchestrator/lib/gate_history.py` | Gate failure pattern detection + trend analysis |
| `orchestrator/lib/agent_performance.py` | Per-agent performance metrics tracking |
| `orchestrator/lib/auto_improver.py` | Auto-improvement engine + audit log |
| `orchestrator/lib/provider_adapters.py` | DeepSeek/Anthropic/Resonix API adapters |
| `orchestrator/lib/escalation_ladder.py` | Flash→Pro→Claude→Reasoning escalation |
| `orchestrator/lib/worktree_isolator.py` | Git worktree isolation for parallel sessions |
| `orchestrator/lib/telemetry.py` | Real-time telemetry + git cost attribution |

### Sub-Agent CLI
| File | Purpose |
|------|---------|
| `tools/subagent/subagent.py` | CLI entry point (spec, code, gate, task, review, explain, config) |
| `tools/subagent/core/config.py` | Model routing configuration loader |

### CI/CD
| File | Purpose |
|------|---------|
| `.github/workflows/claude-review.yml` | Basic PR review pipeline |
| `.github/workflows/claude-hybrid-review.yml` | Full hybrid CI/CD (7 jobs, parallel gates) |
| `.github/scripts/classify_pr.py` | PR change classifier + cost estimator |

### Application & Tests
| File | Purpose |
|------|---------|
| `src/main.py` | Application code (FastAPI hello world) |
| `tests/test_main.py` | 5 API endpoint tests |
| `tests/test_multi_agent_loop.py` | 53 multi-agent system tests |
| `tests/test_hybrid_orchestrator.py` | 67 hybrid orchestration tests |
| `tests/test_phase1_foundation.py` | 53 foundation hardening tests |
| `tests/test_phase2_gates.py` | 41 quality gate system tests |
| `tests/test_phase3_classification.py` | 35 enhanced classification tests |
| `tests/test_phase4_memory.py` | 32 memory & feedback loop tests |
| `tests/test_e2e_pipeline.py` | 11 end-to-end pipeline tests |
| `tests/test_stress_50.py` | 9 stress test + accuracy tests |
| `tests/test_phase6_runtime.py` | 39 provider/runtime hardening tests |
