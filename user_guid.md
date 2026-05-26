# Multi-Agent Claude Code System — User Guide

**Version:** 3.0.0 | **Updated:** 2026-05-26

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
| **Cost unpredictability** — no caps, models waste budget | Per-agent cost caps ($0.50-$5.00), hybrid routing (TACTICAL tasks -> DeepSeek at 1/20th Claude cost) |
| **Pure Claude is expensive** — every task pays premium rates | 60-67% cost reduction: boilerplate, tests, refactoring run on DeepSeek V4 Flash ($0.03/task vs $0.45) |

### Use Cases
- **Full-stack web applications** — React frontend + FastAPI/Express backend + PostgreSQL with coordinated agents
- **API development** — OpenAPI 3.0 endpoints with JWT auth, rate limiting, Zod validation, full test coverage
- **Database migrations** — Safe Prisma schema changes with dry-run, impact analysis, rollback planning
- **Security audits** — OWASP Top 10 scanning, secret detection, dependency CVE checks, compliance validation
- **Legacy refactoring** — Multiple agents analyze different modules in parallel, security auditor guards against regressions
- **PR review automation** — GitHub Actions CI/CD runs security + quality agents on every pull request
- **Team onboarding** — Single-command plugin install gives every developer the same AI team with identical rules

---

## Hardware Requirements

### Minimum (for single-session use, no Agent Teams)
| Component | Requirement | Notes |
|-----------|-------------|-------|
| **CPU** | 2 cores, 2.0 GHz | Claude Code CLI is lightweight; heavy lifting is API-side |
| **RAM** | 4 GB | For the CLI process + local dev server + test runner |
| **Disk** | 500 MB free | For `.venv/`, dependencies, and audit logs |
| **Network** | 1 Mbps stable internet | All model inference happens via Anthropic API |
| **OS** | Windows 10+, macOS 12+, Ubuntu 20.04+ | Claude Code CLI supports all three |
| **Node.js** | 18+ | Required by Claude Code CLI and MCP servers |
| **Python** | 3.11+ | For the orchestrator fallback and FastAPI apps |

### Recommended (for Agent Teams, 5 concurrent agents)
| Component | Requirement | Notes |
|-----------|-------------|-------|
| **CPU** | 4 cores, 3.0 GHz | Parallel subprocess spawn for each teammate |
| **RAM** | 8 GB | Each tmux/shell pane + dev server + test runner |
| **Disk** | 2 GB free | For `.claude/` configs, plugin assets, audit logs, test artifacts |
| **Network** | 5 Mbps stable internet | 5 concurrent API streams to Anthropic |
| **Terminal** | tmux 3.3+ or iTerm2 | Required for Agent Teams split-pane UI |
| **GPU** | Not required | All model inference is cloud-side; GPU does not help |

### API Costs (per task, estimated)
| Agent | Model | Input (1K tokens) | Output (1K tokens) | Typical Task Cost |
|-------|-------|-------------------|--------------------|-------------------|
| Planner | Haiku 3.5 | $0.0008 | $0.004 | ~$0.10 |
| Coder (STRATEGIC) | Sonnet 4.6 | $0.003 | $0.015 | ~$0.30-0.80 |
| Coder (TACTICAL) | DeepSeek V4 Flash | $0.00014 | $0.00028 | ~$0.01-0.05 |
| Tester (STRATEGIC) | Sonnet 4.6 | $0.003 | $0.015 | ~$0.15-0.40 |
| Tester (TACTICAL) | DeepSeek V4 Flash | $0.00014 | $0.00028 | ~$0.01-0.03 |
| Security | Sonnet 4.6 | $0.003 | $0.015 | ~$0.10-0.30 |
| Reviewer | Opus 4.6 | $0.015 | $0.075 | ~$1.00-3.00 |
| Evaluator | Opus 4.6 | $0.015 | $0.075 | ~$0.50-2.00 |
| Security Auditor | Opus 4.6 | $0.015 | $0.075 | ~$0.50-1.50 |
| Reasonix Executor | DeepSeek V4 Flash | $0.00014 | $0.00028 | ~$0.01-0.05 |

**Session budget:** $25.00 max. Hybrid mode cuts typical full feature cost from $3.00-8.00 to $1.50-4.00.

---

## What This Is

This project transforms Claude Code into a **multi-agent software engineering team** with hybrid cost optimization. Instead of one Claude doing everything, a Governor agent coordinates 12 specialist agents — each with specific skills, tools, and quality gates — and routes TACTICAL tasks to DeepSeek V4 Flash for ~93% cost reduction per task.

```
You (Human)
  │
  ▼
Governor Agent (Opus)           ← You talk to this one
  │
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

Hybrid Provider:
  └── reasonix-executor (DeepSeek V4 Flash) — Cost-optimized tactical execution
```

---

## Prerequisites

```powershell
# 1. Enable Agent Teams (required for multi-agent mode)
$env:CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS = "1"

# 2. Activate the virtual environment
.venv\Scripts\Activate.ps1

# 3. Verify dependencies are installed
.venv\Scripts\python -m pytest tests/ -v
# Expected: 125 passed

# 4. (Optional) Set permanent environment variable
setx CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS "1"
```

---

## How to Use — Three Paths

### Path 1: Slash Commands (Interactive, Recommended)

The primary workflow. You stay in control via slash commands; the Governor coordinates agents.

```
Step 1:  /plan "Add rate limiting to the API"
         → Planner outputs structured tasks with dependencies, costs, and parallel groups
         → You review and approve

Step 2:  /code T1     → Coder writes tests, then implements (TDD)
Step 3:  /test        → Tester runs suite, confirms >= 80% coverage
Step 4:  /secure      → Security scans for vulnerabilities
Step 5:  /review      → Reviewer scores code quality (must pass)
Step 6:  /evaluate    → Evaluator validates against original goal
Step 7:  /improve     → Improver analyzes session, updates rules

Result: Production-ready code with tests, security clearance, and quality review.
```

### Path 2: Python Orchestrator (Headless / CI)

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

The orchestrator classifies tasks as STRATEGIC (Claude) or TACTICAL (Reasonix/DeepSeek), executes them in parallel, tracks dual-provider costs, and runs the evaluation gate.

### Path 3: Plugin Distribution (Team Onboarding)

Install the entire multi-agent system as a plugin in any project:

```powershell
# From local directory
claude --plugin-dir H:\multi-agent-claude

# Full parallel orchestration enable
$env:CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS = "1"

# If published to GitHub
/plugin install multi-agent-claude-system@your-org

# Verify
/agents     # Lists 12 installed agents
/skills     # Lists 11 installed skills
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
| `/improve` | After session | Sonnet | Update CLAUDE.md + skill refs with learnings |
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
- Assigns each task to the right agent type (coder, tester, reviewer, security)
- Outputs a JSON task list with acceptance criteria and cost estimates

**Example:**
```
/plan "Add rate limiting to the hello world API"
```

**Output:** A structured plan showing which tasks are parallelizable, estimated costs, and the dependency graph. The Governor presents this for your approval before anything executes.

### `/code` — Implement the Plan

**When to use:** After you approve a plan generated by `/plan`.

**What it does:**
- Reads the task specification from the planner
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
- Reads execution logs to find failure patterns
- Updates CLAUDE.md with new constraints
- Adds patterns to skill references
- Stores successful approaches and failure root causes

### `/api-design` — REST Endpoint Design

**When to use:** Creating new API routes or backend services.

**Enforces:** OpenAPI 3.0 annotations, JWT auth, rate limiting headers, Zod/Pydantic validation, UUIDs in responses, consistent error format.

### `/db-migration` — Database Schema Changes

**When to use:** Modifying database schema (Prisma, SQLAlchemy, etc).

**Enforces:** Dry-run before apply, impact analysis, rollback plan, no DROP without deprecation cycle.

### `/security-scan` — Full Security Audit

**When to use:** Before production deployment or for compliance checks.

**Output:** Structured JSON with severity, OWASP category, file path, line number, and actionable remediation.

---

## Full Workflow: End-to-End

Here's the complete loop, using the Hello World API as an example:

```
Step 1:  /plan "Build a hello world API endpoint"
         → Planner outputs tasks with dependencies, costs, and STRATEGIC/TACTICAL classifications
         → You review and approve

Step 2:  /code T1     → If TACTICAL: Reasonix (DeepSeek Flash) — ~$0.03
         /code T2     → If STRATEGIC: Coder (Sonnet) — ~$0.45

Step 3:  /test        → Tester runs suite, confirms >= 80% coverage
Step 4:  /secure      → Security scans for vulnerabilities (4 tiers)

Step 5:  /review      → Reviewer scores code quality (mandatory for all Reasonix output)

Step 6:  /evaluate    → Evaluator validates against original goal, APPROVE/REJECT

Step 7:  /improve     → Improver analyzes the session + CostTracker hybrid savings report
```

**Result from the Hello World test:** 125/125 tests pass, 64% coverage, security clear across 4 tiers, review score 9.2/10, hybrid cost savings verified.

---

## Enhanced Security (4-Tier Hooks)

The system blocks dangerous operations at four levels before execution:

| Tier | Handler | What It Catches | Example |
|------|---------|-----------------|---------|
| **Command** | Bash script | Pattern-matched dangerous commands | `rm -rf /`, `DROP DATABASE`, `curl \| sh`, `chmod 777` |
| **Prompt** | LLM review | Semantic analysis of file operations | Editing auth/payment/infrastructure files |
| **Agent** | security-auditor | Deep code scan | Hardcoded secrets, SQL injection, XSS, OWASP Top 10 |
| **Provider Isolation** | reasonix-executor guard | Blocks DeepSeek from sensitive paths | auth/, crypto/, .env, prisma/migrations/ |

**Protected paths** — blocked from writes: `/etc`, `~/.ssh`, `.env.production`, `prisma/migrations`

**Production guard** — if `NODE_ENV=production`, all destructive commands are blocked automatically.

**Provider isolation** — Reasonix/DeepSeek tasks are blocked from touching auth, security, crypto, middleware, env, and migration files. All Reasonix output must pass Reviewer (Opus) quality gate (score >= 9/10).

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
| Improver | Sonnet 4.6 | Analysis + writing + cost optimization |
| Reasonix Executor | DeepSeek V4 Flash | Cost-optimized tactical execution ($0.03/task) |
| Frontend-dev | Sonnet 4.6 / DeepSeek Flash | Hybrid: state architecture -> Sonnet, components -> DeepSeek |
| Backend-dev | Sonnet 4.6 / DeepSeek Flash | Hybrid: auth/middleware -> Sonnet, CRUD -> DeepSeek |
| Security-auditor | Opus 4.6 | OWASP Top 10, compliance, deep scan |

---

## Python Orchestrator (Fallback / Hybrid)

When Agent Teams is unavailable or for hybrid cost-optimized execution:

```powershell
# Hybrid mode (classifies + routes STRATEGIC/TACTICAL)
.venv\Scripts\python orchestrator/orchestrator.py --goal "Build a REST API with rate limiting"

# Pure Claude mode (disable Reasonix)
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --no-reasonix

# Dry run — plan + classify only
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --dry-run

# Force mock mode on/off
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --reasonix-mock on

# With custom retry limit
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --max-retries 3
```

The orchestrator classifies each task as STRATEGIC (Claude-only) or TACTICAL (Reasonix/DeepSeek), executes them in parallel with a 5-worker ThreadPoolExecutor, tracks dual-provider costs, and generates a hybrid savings report on completion.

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
.venv\Scripts\python -m pytest tests/ -v              # Run all 125 tests
.venv\Scripts\python -m pytest tests/ -v --cov=orchestrator --cov=src  # Tests with coverage
.venv\Scripts\python -m uvicorn src.main:app --reload # Dev server with hot reload
.venv\Scripts\python orchestrator/orchestrator.py --goal "..."          # Hybrid orchestrator
.venv\Scripts\python orchestrator/orchestrator.py --goal "..." --no-reasonix  # Pure Claude
```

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

# Setup venv
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt

# Enable Agent Teams
$env:CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS = "1"

# Start using
claude /plan "Describe your first goal"
```

---

## CI/CD Integration

The included GitHub Actions workflow (`.github/workflows/claude-review.yml`) runs on every PR:

1. **Test suite** — Python tests with pytest
2. **Security audit** — security-auditor agent scans for OWASP Top 10
3. **Quality check** — frontend-dev + backend-dev agents verify linting
4. **PR comment** — Results posted automatically with pass/fail status

Requires `ANTHROPIC_API_KEY` in repository secrets.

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

---

## Files Reference

| File | Purpose |
|------|---------|
| `CLAUDE.md` | Project constitution — loaded at every session start |
| `multi-agent-claude.md` | Full system documentation (v3.0) |
| `multi-agent-claude-reasonix-integration.md` | Hybrid architecture design + implementation reference |
| `.claude/skills/*/SKILL.md` | 11 skill definitions (8 core + 3 web-dev) |
| `.claude/agents/*.agent.yaml` | 12 agent runtime configs (8 core + 3 web-dev + reasonix-executor) |
| `.claude/hooks/*.json` | 4-tier security hooks (Command/Prompt/Agent/Provider Isolation) |
| `.claude/hooks/*.sh` | Security firewall, audit logger, subagent validator scripts |
| `.mcp.json` | 7 MCP server configurations |
| `.claude-plugin/plugin.json` | v3.0.0 plugin manifest for distribution |
| `.github/workflows/claude-review.yml` | CI/CD PR review pipeline |
| `src/main.py` | Application code (FastAPI hello world) |
| `tests/test_main.py` | 5 API endpoint tests |
| `tests/test_multi_agent_loop.py` | 53 multi-agent system tests |
| `tests/test_hybrid_orchestrator.py` | 67 hybrid orchestration tests (NEW v3.0) |
| `orchestrator/orchestrator.py` | Hybrid Python orchestrator (Claude + Reasonix) |
| `orchestrator/lib/cost_tracker.py` | Dual-provider cost tracking (Anthropic + DeepSeek) |
| `orchestrator/lib/security_hooks.py` | Security scanning + Reasonix task eligibility |
| `orchestrator/lib/task_classifier.py` | STRATEGIC/TACTICAL classification (NEW v3.0) |
| `orchestrator/lib/reasonix_runner.py` | Reasonix executor with mock mode (NEW v3.0) |
| `orchestrator/lib/agent_runner.py` | AgentConfig dataclass + YAML loader |
| `requirements.txt` | Python dependencies |
