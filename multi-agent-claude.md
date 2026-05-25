# Multi-Agent Claude Code System — Final Implementation

**Version:** 2.0.0 | **Commit:** `f438d9c` | **Date:** 2026-05-25 | **Tests:** 58/58 passing

---

## 1. What This Is

A production-ready multi-agent software engineering system built on Claude Code. A Governor agent coordinates 11 specialized agents through a 3-tier security architecture, with a Python orchestrator fallback for headless/CI environments.

```
You (Human)
  |
  v
Governor Agent (Opus)           <-- you talk to this one
  |
  +-- /plan    -> Planner (Haiku)        -- task decomposition
  +-- /code    -> Coder (Sonnet)         -- implementation (TDD)
  +-- /test    -> Tester (Sonnet)        -- validation + coverage
  +-- /secure  -> Security (Sonnet)      -- command/code scanning
  +-- /review  -> Reviewer (Opus)        -- code quality review
  +-- /evaluate -> Evaluator (Opus)      -- goal validation
  +-- /improve -> Improver (Sonnet)      -- retrospective + rule updates

Web-Dev Specialist Agents:
  +-- frontend-dev (Sonnet)       -- React 18 + TypeScript + Tailwind
  +-- backend-dev (Sonnet)        -- FastAPI/Express + Prisma + OpenAPI
  +-- security-auditor (Opus)     -- OWASP Top 10 + secrets + CVE
```

**Two execution modes:**
- **Agent Teams** (primary): Governor delegates via `TeamCreate`/slash commands, up to 5 concurrent agents
- **Python Orchestrator** (fallback): `orchestrator/orchestrator.py` shells out to `claude` CLI with ThreadPoolExecutor

---

## 2. Directory Structure (Actual)

```
H:\multi-agent-claude\
├── CLAUDE.md                          # Project constitution (3-tier: user/project/subdirectory)
├── .mcp.json                          # 7 MCP server configurations
├── multi-agent-claude.md              # This file
├── user_guid.md                       # End-user guide with workflows
├── requirements.txt                   # Python dependencies (FastAPI, pytest, PyYAML)
├── .gitignore
├── .claude/
│   ├── settings.json                  # Hooks, agent teams, cost controls, automations
│   ├── settings.local.json            # Local MCP/permission overrides (gitignored)
│   ├── skills/
│   │   ├── planner/SKILL.md           # + references/planning-patterns.md
│   │   ├── coder/SKILL.md             # + references/security-rules.md, style-guide.md
│   │   ├── tester/SKILL.md            # + references/test-patterns.md
│   │   ├── security/SKILL.md          # + references/dangerous-patterns.md
│   │   ├── reviewer/SKILL.md           # + references/review-criteria.md
│   │   ├── evaluator/SKILL.md          # + references/acceptance-criteria.md
│   │   ├── improver/SKILL.md           # + references/optimization-patterns.md
│   │   ├── api-design/SKILL.md        # Web-dev specialist
│   │   ├── db-migration/SKILL.md      # Web-dev specialist
│   │   └── security-scan/SKILL.md     # Web-dev specialist
│   ├── agents/
│   │   ├── governor.agent.yaml
│   │   ├── planner.agent.yaml
│   │   ├── coder.agent.yaml
│   │   ├── tester.agent.yaml
│   │   ├── security.agent.yaml
│   │   ├── reviewer.agent.yaml
│   │   ├── evaluator.agent.yaml
│   │   ├── improver.agent.yaml
│   │   ├── frontend-dev.agent.yaml
│   │   ├── backend-dev.agent.yaml
│   │   └── security-auditor.agent.yaml
│   └── hooks/
│       ├── pre-execution.json         # 3-tier PreToolUse handlers (command/prompt/agent)
│       ├── post-execution.json        # PostToolUse audit logging
│       ├── cost-alert.json            # Cost threshold alerts
│       ├── security_firewall.sh       # Command-pattern blocker + secret detection
│       ├── audit_logger.sh            # Structured JSONL audit logging
│       └── subagent_validator.sh      # SubagentStop output validation
├── .claude-plugin/
│   └── plugin.json                    # v2.0.0 plugin manifest for /plugin install
├── .github/
│   └── workflows/
│       └── claude-review.yml          # CI/CD PR review pipeline
├── orchestrator/
│   ├── __init__.py
│   ├── orchestrator.py                # Main orchestrator: plan -> execute -> evaluate -> improve
│   └── lib/
│       ├── __init__.py
│       ├── agent_runner.py            # AgentConfig dataclass + YAML loader
│       ├── cost_tracker.py            # CostEntry + CostTracker with budget enforcement
│       └── security_hooks.py          # Pre-compiled regex patterns + SecurityHook class
├── src/
│   └── main.py                        # FastAPI hello-world app
└── tests/
    ├── test_main.py                   # 5 API endpoint tests (TestClient)
    └── test_multi_agent_loop.py       # 53 system tests (security, cost, configs, skills, hooks)
```

---

## 3. Three-Tier CLAUDE.md Architecture

### Tier 1: User (`~/.claude/CLAUDE.md`)
Global preferences — model selection, aliases, personal security rules. Applies to all projects.

### Tier 2: Project (`./CLAUDE.md`)
Project constitution. Tech stack (FastAPI + React + pytest), multi-agent rules, cost controls, validated patterns, security policies. **Loaded every session.**

### Tier 3: Subdirectory (e.g., `./frontend/CLAUDE.md`)
Domain-specific rules scoped to a subdirectory. Agents respect these boundaries automatically. Example: frontend agents restricted to `/frontend` and `/shared`, never touching `/backend` or `/prisma`.

---

## 4. Agent Configuration

| Agent | Model | Max Turns | Cost Cap | Role |
|-------|-------|-----------|----------|------|
| governor | Opus 4.6 | 25 | — | Human-facing coordinator, delegate-only |
| planner | Haiku 3.5 | 15 | $0.50 | Task decomposition, read-only |
| coder | Sonnet 4.6 | 25 | $2.00 | TDD implementation |
| tester | Sonnet 4.6 | 20 | $1.00 | Validation + coverage >= 80% |
| security | Sonnet 4.6 | 10 | $0.50 | Command/code scanning |
| reviewer | Opus 4.6 | 15 | $3.00 | Code quality, score >= 9/10 |
| evaluator | Opus 4.6 | 10 | $2.00 | Goal validation, APPROVE/REJECT |
| improver | Sonnet 4.6 | 15 | $1.00 | Retrospective, rule updates |
| frontend-dev | Sonnet 4.6 | — | — | React 18 + TypeScript + Tailwind + WCAG 2.1 AA |
| backend-dev | Sonnet 4.6 | — | — | FastAPI/Express + Prisma + OpenAPI 3.0 + Zod |
| security-auditor | Opus 4.6 | — | — | OWASP Top 10, read-only full-codebase scan |

**Model pricing used by the orchestrator:**

| Model | Input $/1K tokens | Output $/1K tokens |
|-------|-------------------|--------------------|
| claude-haiku-3-5 | $0.0008 | $0.004 |
| claude-sonnet-4-6 | $0.003 | $0.015 |
| claude-opus-4-6 | $0.015 | $0.075 |

Session limit: $25.00. Auto-compaction at 80% context usage.

---

## 5. Security Architecture (3-Tier Hooks)

### Tier 1: Command Handler (Bash script)
**File:** `.claude/hooks/security_firewall.sh`

Blocks dangerous patterns before execution:
- System destruction: `rm -rf /`, `rm -rf ~`, `dd if=/dev/zero`
- Database destruction: `DROP DATABASE`, `DROP TABLE`
- Remote code execution: `curl ... | sh`, `wget ... | bash`
- Privilege escalation: `sudo`, `chmod 777`, `mkfs`
- Fork bombs: `:(){ :|:& };:`
- Protected paths: `/etc`, `/root`, `~/.ssh`, `.env.production`, `.env`, `prisma/migrations`, `/proc`, `/sys`
- Secret detection: blocks writes containing `password=`, `api_key=`, `secret=`, `token=` assignments
- Production guard: blocks all destructive commands when `NODE_ENV=production` or `ENV=production`

Returns structured JSON: `{"block": true/false, "reason": "...", "severity": "critical|high"}`

### Tier 2: Prompt Handler (LLM review)
Reviews file operations semantically. If the operation touches auth, payment, or infrastructure configs, it is DENIED. If it writes secrets or API keys, it is DENIED.

### Tier 3: Agent Handler (security-auditor)
Spawns the security-auditor subagent to deep-scan file content for hardcoded secrets, SQL injection patterns, XSS vulnerabilities before any Write operation.

### Python Security Library
**File:** `orchestrator/lib/security_hooks.py`

All regex patterns are **pre-compiled at module level** for performance. Three pattern categories:

- **`DANGEROUS_PATTERNS`** (12 patterns): Command injection, disk wipes, fork bombs, privilege escalation
- **`SECRET_PATTERNS`** (3 patterns): Hardcoded passwords, API keys, secrets/tokens — with minimum length thresholds
- **`INJECTION_PATTERNS`** (7 patterns): SQL injection via f-strings, command injection via `os.system`/`subprocess`, code injection via `eval`/`exec`/`__import__`

**`SecurityHook` class methods:**

| Method | Purpose |
|--------|---------|
| `scan_command(command) -> (bool, str)` | Scan shell command for dangerous patterns |
| `scan_code(filepath, content) -> List[Dict]` | Scan source code with line-level issue location |
| `check_resource_limits(tokens, max) -> bool` | Enforce token budget with type validation |
| `sanitize_input(value, max_length) -> str` | Null-byte stripping + length truncation |

### Hook Lifecycle Events
- **PreToolUse** (Bash, Edit, Write): Command firewall + prompt review + agent security scan
- **PostToolUse** (Edit, Write): Audit logging to `.claude/audit.jsonl`
- **SessionEnd**: Session archive
- **SubagentStop**: Output validation

---

## 6. Python Orchestrator

**File:** `orchestrator/orchestrator.py` (307 lines)

The orchestrator is the headless/CI fallback when Agent Teams is unavailable. It imports from `orchestrator.lib.security_hooks` and `orchestrator.lib.cost_tracker` — single source of truth for security and cost logic.

### CLI Usage
```powershell
# Plan and execute
.venv\Scripts\python orchestrator/orchestrator.py --goal "Build a REST API with rate limiting"

# Dry run (plan only)
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --dry-run

# Custom retries
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --max-retries 3
```

### Architecture

```
MultiAgentOrchestrator
  ├── CostTracker         -- per-agent budget tracking, cost reports
  ├── SecurityHook        -- prompt scanning before agent execution
  └── AgentRunner         -- subprocess-based agent execution
       └── _estimate_cost -- token-based cost from model pricing (4 chars ~ 1 token)
```

**`MultiAgentOrchestrator` workflow:**
1. **`plan(goal)`** — runs planner agent, extracts JSON from output (handles markdown fences), validates task structure
2. **`execute_parallel(tasks)`** — ThreadPoolExecutor with 5 workers, DAG dependency resolution, deadlock detection (distinguishes "stuck running" from circular deps)
3. **`evaluate(goal, tasks)`** — runs evaluator agent against acceptance criteria
4. **`improve(tasks)`** — runs improver agent for retrospective

**Key hardening (commit `f438d9c`):**
- `_extract_json()` handles markdown-fenced, inline, and malformed JSON from agent output
- `plan()` validates `tasks` key exists, skips malformed entries, rejects zero-task outputs
- `execute_parallel()` detects tasks stuck in "running" state vs. circular dependency deadlocks
- Token-based cost estimation replaces hardcoded `$0.10` per run
- Prompt security-scan before each agent execution

### Library Modules

**`orchestrator/lib/cost_tracker.py`:**
- `CostEntry` dataclass — agent, task_id, tokens, cost, timestamp
- `CostTracker` class — per-agent limits, `is_over_budget()`, formatted reports

**`orchestrator/lib/agent_runner.py`:**
- `AgentConfig` dataclass — name, model, max_turns, cost_cap, temperature, tools
- `load_agent_config(yaml_path)` — YAML-to-AgentConfig loader

---

## 7. MCP Servers

Configured in `.mcp.json` (7 servers):

| Server | Package | Purpose |
|--------|---------|---------|
| **filesystem** | `@modelcontextprotocol/server-filesystem` | File operations within project bounds |
| **memory** | `@modelcontextprotocol/server-memory` | Persistent knowledge graph across sessions |
| **github** | `@modelcontextprotocol/server-github` | PR reviews, issue management (requires `$GITHUB_TOKEN`) |
| **postgres** | `@modelcontextprotocol/server-postgres` | Schema exploration, query testing (requires `$DB_USER`, `$DB_PASSWORD`) |
| **puppeteer** | `@modelcontextprotocol/server-puppeteer` | Browser automation, screenshots |
| **brave-search** | `@modelcontextprotocol/server-brave-search` | Real-time web research (requires `$BRAVE_API_KEY`) |
| **context7** | `@modelcontextprotocol/server-context7` | Documentation accuracy verification |

All use `streamable-http` transport (2026 standard). Environment variables use `${VAR}` substitution.

---

## 8. Skills System

### Core Development Loop (7 skills)

| Skill | Model | When | Key Rule |
|-------|-------|------|----------|
| `/plan` | Haiku | New goal/feature | Read-only, output JSON task DAG with dependencies & parallel groups |
| `/code` | Sonnet | Implementation | TDD first, return complete files (no TODO/FIXME), max 3 attempts |
| `/test` | Sonnet | After code | Coverage >= 80%, deterministic tests only |
| `/secure` | Sonnet | Before deploy | Block dangerous patterns, scan for secrets |
| `/review` | Opus | After tests pass | Score >= 9/10 required, every issue has actionable fix |
| `/evaluate` | Opus | All tasks done | Validate against original goal, APPROVE/REJECT decision |
| `/improve` | Sonnet | After session | Update CLAUDE.md + skill references with learnings |

### Web Development Specialists (3 skills)

| Skill | Model | When | Standards |
|-------|-------|------|-----------|
| `api-design` | Sonnet | REST endpoints | OpenAPI 3.0, JWT auth, rate limiting headers, Zod validation, UUIDs |
| `db-migration` | Sonnet | Schema changes | Dry-run first, impact analysis, rollback plan, no DROP without deprecation |
| `security-scan` | Opus | Full security audit | OWASP Top 10, secrets detection, dependency CVEs, structured JSON report |

Each skill has a `SKILL.md` with YAML frontmatter and a `references/` directory for domain-specific patterns.

---

## 9. Full Workflow

```
Step 1: /plan "Build a hello world API endpoint"
        -> Planner outputs structured tasks with dependencies, costs, parallel groups
        -> You review and approve

Step 2: /code T1    -> Coder writes failing tests (TDD red)
Step 3: /code T2    -> Coder implements the API (TDD green)

Step 4: /test       -> Tester runs suite, confirms >= 80% coverage
Step 5: /secure     -> Security scans for vulnerabilities
Step 6: /review     -> Reviewer scores code quality (must pass step 4)

Step 7: /evaluate   -> Evaluator starts server, curls endpoints, validates goal

Step 8: /improve    -> Improver analyzes session, updates rules
```

**Evaluation decision matrix:**
| Criteria Met | Tests Pass | Security Clear | Result |
|-------------|-----------|----------------|--------|
| 100% | Yes | Yes | APPROVE |
| >= 80% | Yes | Yes | CONDITIONAL PASS |
| < 80% or any no | — | — | REJECT |

---

## 10. Quick Start

```powershell
# 1. Enable Agent Teams
$env:CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS = "1"

# 2. Activate venv + verify tests
.venv\Scripts\Activate.ps1
.venv\Scripts\python -m pytest tests/ -v
# Expected: 58 passed in ~0.3s

# 3. Start dev server
.venv\Scripts\python -m uvicorn src.main:app --reload --host 127.0.0.1 --port 8000

# 4. Interactive API docs
# Open http://127.0.0.1:8000/docs

# 5. Use the skill workflow
claude /plan "Build a hello world API endpoint"

# 6. Use the Python orchestrator
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --max-retries 2
```

---

## 11. Test Suite

**58 tests in 2 files:**

| File | Class | Tests | Focus |
|------|-------|-------|-------|
| `tests/test_main.py` | `TestHelloWorldAPI` | 5 | HTTP endpoint: 200, 404, content-type, empty params |
| `tests/test_multi_agent_loop.py` | `TestSecurityHook` | 12 | Dangerous command blocking, secret detection, injection scanning |
| | `TestCostTracker` | 6 | Budget tracking, enforcement, reporting |
| | `TestMultiAgentLoop` | 3 | Plan format, DAG validation, cost sum |
| | `TestAgentConfigs` | 3 | All 11 agent YAML configs present + required fields |
| | `TestSkillsExist` | 3 | All 10 skills + 7 reference files present |
| | `TestHooksExist` | 4 | Hook scripts + configs + 3-tier handler validation |
| | `TestEnhancedSecurity` | 9 | Extended dangerous patterns, eval/exec detection, resource limits |
| | `TestWebDevAgentConfigs` | 3 | Frontend/backend/security-auditor agent field validation |
| | `TestCICD` | 3 | Workflow file, security audit step, PR trigger |
| | `TestMCPConfig` | 2 | MCP file existence, all 7 servers configured |
| | `TestPluginManifest` | 3 | Version check, skill/agent components listed |

Run with coverage:
```powershell
.venv\Scripts\python -m pytest tests/ -v --cov=orchestrator --cov=src
```

---

## 12. CI/CD Integration

GitHub Actions workflow at `.github/workflows/claude-review.yml`:

- **Trigger:** `pull_request` (opened, synchronize)
- **Steps:**
  1. Checkout + setup Claude Code CLI
  2. Security audit (security-auditor subagent, JSON report)
  3. Quality check (frontend-dev + backend-dev subagents)
  4. PR comment with pass/fail status

Requires `ANTHROPIC_API_KEY` in repository secrets.

---

## 13. Plugin Distribution

Plugin manifest at `.claude-plugin/plugin.json` (v2.0.0). Install in any project:

```powershell
# From local directory
claude --plugin-dir H:\multi-agent-claude

# If published to GitHub
/plugin install multi-agent-claude-system@your-org
```

---

## 14. Dependencies

**`requirements.txt`:**
- `fastapi>=0.115.0,<1.0.0`
- `uvicorn[standard]>=0.34.0,<1.0.0`
- `httpx>=0.28.0,<1.0.0`
- `pytest>=9.0.0,<10.0.0`
- `pytest-cov>=6.0.0,<7.0.0`
- `pyyaml>=6.0,<7.0`

**External requirements:**
- Python 3.11+
- Node.js 18+ (for Claude Code CLI and MCP servers)
- Claude Code CLI (for agent execution)
- `$env:CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS = "1"` (for multi-agent mode)

---

## 15. Maintenance Cadence

| Frequency | Task |
|-----------|------|
| **Each session** | Run `/improve` to analyze and refine rules |
| **Weekly** | Review `.claude/audit.jsonl`, refine forbidden patterns, fix false positives |
| **Bi-weekly** | Update skills based on team retrospectives |
| **Monthly** | Rotate API keys, review MCP permissions |
| **Quarterly** | Audit Agent Teams usage, optimize model selection, review cost trends |

---

## 16. Commit History

| Commit | Date | Description |
|--------|------|-------------|
| `f438d9c` | 2026-05-25 | refactor: consolidate security hooks, improve orchestrator robustness |
| `eee4d7b` | 2026-05-22 | Initial commit: Multi-Agent Claude Code System v2.0.0 |
