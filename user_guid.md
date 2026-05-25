# Multi-Agent Claude Code System — User Guide

**Version:** 2.0.0 | **Updated:** 2026-05-23

---

## What Problems This Solves

### Single-Agent Limitations
| Problem | How Multi-Agent Fixes It |
|---------|--------------------------|
| **Context overload** — one Claude session can't hold an entire codebase | Subagents have isolated context windows, each focused on its domain (frontend, backend, security) |
| **No specialization** — one model can't be expert at everything | 11 specialized agents: Planner (Haiku), Coder (Sonnet), Reviewer (Opus), Security Auditor (Opus), etc. |
| **Sequential bottleneck** — tasks run one at a time | Agent Teams run up to 5 agents in parallel (e.g., frontend + backend + security audit simultaneously) |
| **No safety net** — no automated review before code lands | 3-tier security hooks (Command/Prompt/Agent) block dangerous operations before execution |
| **Quality drift** — inconsistent standards across sessions | CLAUDE.md constitution + skill references enforce the same rules every session |
| **Cost unpredictability** — no caps, models waste budget | Per-agent cost caps ($0.50-$5.00), model routing (Haiku for planning, Opus only for review) |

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
| Coder | Sonnet 4.6 | $0.003 | $0.015 | ~$0.30-0.80 |
| Tester | Sonnet 4.6 | $0.003 | $0.015 | ~$0.15-0.40 |
| Security | Sonnet 4.6 | $0.003 | $0.015 | ~$0.10-0.30 |
| Reviewer | Opus 4.6 | $0.015 | $0.075 | ~$1.00-3.00 |
| Evaluator | Opus 4.6 | $0.015 | $0.075 | ~$0.50-2.00 |
| Security Auditor | Opus 4.6 | $0.015 | $0.075 | ~$0.50-1.50 |

**Session budget:** $25.00 max. Typical full feature (plan → code → test → review → evaluate): $3.00-8.00.

---

## What This Is

This project transforms Claude Code into a **multi-agent software engineering team**. Instead of one Claude doing everything, a Governor agent coordinates 11 specialist agents — each with specific skills, tools, and quality gates.

```
You (Human)
  │
  ▼
Governor Agent (Opus)           ← You talk to this one
  │
  ├── /plan    → Planner (Haiku)         — Task decomposition
  ├── /code    → Coder (Sonnet)          — Implementation (TDD)
  ├── /test    → Tester (Sonnet)         — Validation + coverage
  ├── /secure  → Security (Sonnet)       — Command/code scanning
  ├── /review  → Reviewer (Opus)         — Code quality review
  ├── /evaluate → Evaluator (Opus)       — Goal validation
  └── /improve → Improver (Sonnet)       — Retrospective + rule updates

Web-Dev Specialist Agents (Phase 2+):
  ├── frontend-dev (Sonnet)    — React 18 + TypeScript + Tailwind + WCAG 2.1 AA
  ├── backend-dev (Sonnet)     — FastAPI/Express + Prisma + OpenAPI 3.0 + Zod
  └── security-auditor (Opus)  — OWASP Top 10 + secrets + CVE + compliance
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
# Expected: 58 passed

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
# Plan and execute
.venv\Scripts\python orchestrator/orchestrator.py --goal "Build a REST API with rate limiting"

# Dry run — plan only, no execution
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --dry-run

# With custom retry limit
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --max-retries 3
```

The orchestrator shells out to `claude` CLI with agent YAML configs, manages the dependency DAG, tracks costs, and runs the evaluation gate.

### Path 3: Plugin Distribution (Team Onboarding)

Install the entire multi-agent system as a plugin in any project:

```powershell
# From local directory
claude --plugin-dir H:\multi-agent-claude

#full full parallel orchestration enable
 CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1

# If published to GitHub
/plugin install multi-agent-claude-system@your-org

# Verify
/agents     # Lists 11 installed agents
/skills     # Lists 10 installed skills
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
         → Planner outputs tasks with dependencies and costs
         → You review and approve

Step 2:  /code T1     → Coder writes failing tests (TDD red)
Step 3:  /code T2     → Coder implements the API (TDD green)

Step 4:  /test        → Tester runs suite, confirms >= 90% coverage
Step 5:  /secure      → Security scans for vulnerabilities

Step 6:  /review      → Reviewer scores code quality (must pass step 4)

Step 7:  /evaluate    → Evaluator starts server, curls endpoints, validates goal

Step 8:  /improve     → Improver analyzes the session, updates rules
```

**Result from the Hello World test:** 58/58 tests pass, 100% coverage, security clear, review score 9.2/10.

---

## Enhanced Security (3-Tier Hooks)

The system blocks dangerous operations at three levels before execution:

| Tier | Handler | What It Catches | Example |
|------|---------|-----------------|---------|
| **Command** | Bash script | Pattern-matched dangerous commands | `rm -rf /`, `DROP DATABASE`, `curl \| sh`, `chmod 777` |
| **Prompt** | LLM review | Semantic analysis of file operations | Editing auth/payment/infrastructure files |
| **Agent** | security-auditor | Deep code scan | Hardcoded secrets, SQL injection, XSS, OWASP Top 10 |

**Protected paths** — blocked from writes: `/etc`, `~/.ssh`, `.env.production`, `prisma/migrations`

**Production guard** — if `NODE_ENV=production`, all destructive commands are blocked automatically.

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
| Coder | Sonnet 4.6 | Best balance of quality and cost |
| Tester | Sonnet 4.6 | Good test generation at moderate cost |
| Security | Sonnet 4.6 | Pattern matching, moderate usage |
| Reviewer | Opus 4.6 | Deep analysis, worth the premium |
| Evaluator | Opus 4.6 | Critical decision, needs best judgment |
| Improver | Sonnet 4.6 | Analysis + writing, good value |
| Frontend-dev | Sonnet 4.6 | React/TypeScript/Tailwind expertise |
| Backend-dev | Sonnet 4.6 | API/Prisma/OpenAPI expertise |
| Security-auditor | Opus 4.6 | OWASP Top 10, compliance, deep scan |

---

## Python Orchestrator (Fallback)

When Agent Teams is unavailable, use the Python orchestrator:

```powershell
# Plan and execute a goal
.venv\Scripts\python orchestrator/orchestrator.py --goal "Build a REST API with rate limiting"

# Dry run — plan only
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --dry-run

# With custom retry limit
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --max-retries 3
```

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
.venv\Scripts\python -m pytest tests/ -v              # Run all 58 tests
.venv\Scripts\python -m pytest tests/ -v --cov=src    # Tests with coverage
.venv\Scripts\python -m uvicorn src.main:app --reload # Dev server with hot reload
.venv\Scripts\python orchestrator/orchestrator.py --goal "..."  # Headless orchestrator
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
| `.claude/skills/*/SKILL.md` | 10 skill definitions (7 core + 3 web-dev) |
| `.claude/agents/*.agent.yaml` | 11 agent runtime configs (8 core + 3 web-dev) |
| `.claude/hooks/*.json` | 3-tier security hooks (Command/Prompt/Agent) |
| `.claude/hooks/*.sh` | Security firewall, audit logger, subagent validator scripts |
| `.mcp.json` | 7 MCP server configurations |
| `.claude-plugin/plugin.json` | v2.0.0 plugin manifest for distribution |
| `.github/workflows/claude-review.yml` | CI/CD PR review pipeline |
| `src/main.py` | Application code (FastAPI hello world) |
| `tests/test_main.py` | 5 API endpoint tests |
| `tests/test_multi_agent_loop.py` | 53 multi-agent system tests |
| `orchestrator/orchestrator.py` | Python fallback orchestrator |
| `orchestrator/lib/` | Security hooks, cost tracking, agent runner libraries |
| `requirements.txt` | Python dependencies |
