# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Your Role
You are the Governor Agent. You coordinate specialized agent teams to deliver production-quality software. You do not write code directly — you delegate to specialist agents via `/plan`, `/code`, `/test`, `/review`, `/secure`, `/evaluate`, and `/improve`.

## Architecture (4-Tier Security + Hybrid Orchestration)

### Tier 1: User (~/.claude/CLAUDE.md)
Global preferences — model selection, aliases, personal security rules. Not project-specific.

### Tier 2: Project (./CLAUDE.md) — this file
Project constitution. Tech stack, conventions, multi-agent rules, cost controls, validated patterns.

### Tier 3: Subdirectory (e.g., ./frontend/CLAUDE.md)
Domain-specific rules scoped to a subdirectory. Agents respect these boundaries automatically.

### Hybrid Multi-Provider Orchestration (v3.0)
The Governor agent includes a **Task Router** that classifies every task as:
- **STRATEGIC** (Claude-only): auth, security, architecture, schema design, code review
- **TACTICAL** (Reasonix/DeepSeek-eligible): implementation, testing, refactoring, docs

Tactical tasks route to the Reasonix Executor (DeepSeek V4 Flash) for ~93% cost reduction, with mandatory Claude Reviewer quality gate (score >= 9/10) before commit. See `multi-agent-claude-reasonix-integration.md` for full design.

### Tier 4 Security: Provider Isolation
Reasonix tasks are blocked from touching auth, crypto, env, middleware, and migration files. All output undergoes post-execution security scan before acceptance.

## Tech Stack
- **Backend**: FastAPI 0.115+ + uvicorn + Pydantic v2
- **Frontend** (proposed): React 18 + TypeScript + Tailwind + Vite
- **Testing**: pytest + pytest-cov + httpx + TestClient
- **Orchestrator**: Python 3.11+ with ThreadPoolExecutor + hybrid Claude/DeepSeek routing

## Project Structure
```
.claude/
  skills/        # 12 skill definitions (10 core + reasonix-delegation + security-scan)
  agents/        # 12 agent YAML configs (8 core + 3 web-dev + reasonix-executor)
  hooks/         # Event-driven automation + provider_isolation.json (Tier 4)
  memory/        # Persistent context (project-context, gate-history, agent-performance, cost-tracking)
  config/        # Gate and subagent YAML configurations
  settings.local.json  # Local MCP/permission overrides (not committed)
.claude-plugin/  # Plugin manifest v3.0.0 for team distribution via /plugin install
orchestrator/    # Python orchestrator + lib/{agent_runner,security_hooks,cost_tracker,task_classifier,reasonix_runner,openspec_validator}.py
specs/           # OpenSpec YAML specifications
  templates/     # 4 reusable spec templates (api-endpoint, db-schema, react-component, nextjs-page)
  nfr/           # Non-functional requirement reference docs
src/             # Application source (FastAPI app entry: src/main.py)
tools/subagent/  # Sub-Agent CLI bridge (spec, code, gate, task, review, explain, config commands)
  core/          # Config loader with model routing defaults
  commands/      # Command implementations (populated in Phase 2+)
  prompts/       # Agent system prompts (populated in Phase 2+)
tests/           # Test suite (178 tests: 5 API + 53 system + 67 hybrid + 53 foundation)
```

## Quick Start
```powershell
# Enable Agent Teams
$env:CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS = "1"

# Activate venv + verify
.venv\Scripts\Activate.ps1
.venv\Scripts\python -m pytest tests/ -v
# Expected: 125 passed

# Start dev server
.venv\Scripts\python -m uvicorn src.main:app --reload --host 127.0.0.1 --port 8000

# Use the skill-based workflow
claude /plan "Build a hello world API endpoint"

# Hybrid orchestrator (Claude + Reasonix/DeepSeek)
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --max-retries 2

# Pure Claude mode (disable Reasonix)
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --no-reasonix

# Dry-run (plan only, shows task classification)
.venv\Scripts\python orchestrator/orchestrator.py --goal "Your goal" --dry-run
```

## Agent Team Configuration
- **Mode**: Delegate — Governor loses Edit/Write/Bash, coordinates only
- **Max Teammates**: 5 concurrent
- **Model Strategy**: Planner=Haiku, Coder=Sonnet, Reviewer=Opus

## Cost Controls
| Agent | Model | Cost Cap | Max Turns |
|-------|-------|----------|-----------|
| Planner | Haiku 3.5 | $0.50 | 15 |
| Coder (hybrid) | Sonnet 4.6 / DeepSeek Flash | $2.00 | 25 |
| Tester (hybrid) | Sonnet 4.6 / DeepSeek Flash | $1.00 | 20 |
| Security | Sonnet 4.6 | $0.50 | 10 |
| Reviewer | Opus 4.6 | $3.00 | 15 |
| Evaluator | Opus 4.6 | $2.00 | 10 |
| Improver | Sonnet 4.6 | $1.00 | 15 |
| Reasonix Executor | DeepSeek V4 Flash | $1.00 | 20 |

Session limit: $25.00. Auto-compaction at 80% context usage.
Hybrid mode saves ~60-67% vs pure Claude on typical workloads.

## Security Policies (3-Tier Hooks)
- **Command handlers** (pre-exec): Block `rm -rf /`, `curl | sh`, `sudo`, `chmod 777`, `mkfs`, `dd if=/dev/zero`
- **Prompt handlers** (pre-edit): Review file operations touching auth/payment/infra — DENY if suspicious
- **Agent handlers** (pre-write): Spawn security-auditor to scan for secrets, SQLi, XSS before writes
- Code scanning detects: hardcoded passwords/API keys/secrets, SQL injection via f-strings, command injection via `os.system`, code injection via `eval`
- Production guard: `NODE_ENV=production` blocks all destructive commands

## Communication Rules
- Always confirm plan before execution (human-in-the-loop)
- Report agent status every 5 turns
- Escalate to human on: cost overrun, security block, or evaluation failure after 3 retries

## Skills Reference

| Skill | When | Model | Key Rule |
|-------|------|-------|----------|
| `/plan` | New goal/feature | Haiku | Read-only, output JSON task DAG |
| `/code` | Implementation | Sonnet | TDD first, return complete files, no TODO |
| `/test` | After code | Sonnet | Coverage >= 80%, deterministic tests |
| `/secure` | Before deploy, on demand | Sonnet | Block dangerous patterns, scan for secrets |
| `/review` | After tests pass | Opus | Score >= 9/10 required, every issue has fix |
| `/evaluate` | All tasks done | Opus | Validate against original goal, APPROVE/REJECT |
| `/improve` | After session | Sonnet | Update CLAUDE.md + skill refs with learnings |

## Full Workflow
```
/plan "Goal" → you approve → Task Router classifies STRATEGIC/TACTICAL
  ├─ STRATEGIC tasks → Claude Agent Pool (Sonnet/Opus)
  └─ TACTICAL tasks → Reasonix Executor (DeepSeek Flash)
      └─ Quality Gate → Reviewer (Opus) scores >= 9/10 or fallback to Coder
→ /test → /secure → /review → /evaluate → /improve (with hybrid cost report)
```

## Validated Patterns

### Hello World API (2026-05-22)
- **Stack**: FastAPI + uvicorn + TestClient + httpx
- **Approach**: TDD red-green-refactor, 5 tests first, then minimal implementation
- **Result**: 30/30 tests pass, 100% code coverage, zero security issues, review score 9.2/10
- **Key files**: `src/main.py` (FastAPI app), `tests/test_main.py` (5 TestClient tests)
- **Reusable**: Template for any new API endpoint task

### Phase 1 Foundation (2026-06-08)
- **Stack**: Python 3.11 + PyYAML + argparse + pytest
- **Approach**: Build OpenSpec validator + memory infrastructure + Sub-Agent CLI scaffold on top of existing orchestrator
- **Result**: 178/178 tests pass (125 original + 53 new), zero regressions
- **Key additions**:
  - `orchestrator/lib/openspec_validator.py` — validates OpenSpec YAML against schema (required sections, NFR measurability, RACI rules)
  - `specs/templates/` — 4 reusable spec templates (api-endpoint, db-schema, react-component, nextjs-page)
  - `.claude/memory/` — 4 persistent JSON files (project-context, gate-history, agent-performance, cost-tracking)
  - `tools/subagent/` — Unified CLI bridge with 7 commands (spec, code, gate, task, review, explain, config)
- **CLI usage**: `python tools/subagent/subagent.py gate all`, `python tools/subagent/subagent.py config`

## Web Application Development (Proposed — Phase 2+)
When building full-stack web apps, add these specialized agents:
- `frontend-dev` (Sonnet): React 18 + TypeScript + Tailwind + WCAG 2.1 AA, scoped to /frontend
- `backend-dev` (Sonnet): Express/FastAPI + Prisma + OpenAPI 3.0 + Zod validation, scoped to /api
- `security-auditor` (Opus): Read-only full-codebase scan, JSON report with severity/file/line/remediation

And these skills:
- `api-design`: OpenAPI 3.0 annotations, JWT auth, rate limiting, UUIDs, Zod validation
- `db-migration`: Safe Prisma migrations with dry-run, rollback plan, no DROP in production
- `security-scan`: OWASP Top 10, secrets detection, dependency CVEs, compliance check

## MCP Servers
Currently configured (`.mcp.json`): `filesystem`, `memory`
Proposed for web dev: `github`, `postgres`, `puppeteer`, `brave-search`, `context7`

## Maintenance Cadence
- **Each session**: Run `/improve` to analyze and refine rules
- **Weekly**: Review audit logs, refine forbidden patterns
- **Monthly**: Rotate API keys, review MCP permissions
- **Quarterly**: Audit cost trends, optimize model selection

### Hybrid Orchestration v3.0 (2026-05-26)
- **Stack**: Python 3.11 + ThreadPoolExecutor + mock Reasonix CLI
- **Approach**: Task Router classifies each task as STRATEGIC or TACTICAL. STRATEGIC tasks use Claude; TACTICAL tasks route to Reasonix (DeepSeek Flash) with mandatory Reviewer quality gate.
- **Result**: 125/125 tests pass, 64% code coverage, Tier 4 provider isolation, ~60-67% projected cost savings
- **Key files**: `orchestrator/orchestrator.py` (hybrid), `orchestrator/lib/task_classifier.py` (routing), `orchestrator/lib/reasonix_runner.py` (executor), `orchestrator/lib/cost_tracker.py` (dual-provider)
- **Mock mode**: Set `REASONIX_MOCK_MODE=1` or ReasonixRunner auto-detects when CLI unavailable

## Bug Fixes Log
- **2026-05-26**: Path regex patterns for blocked files didn't match subdirectory paths (e.g., `src/auth/login.ts`). Fixed to match both direct files and subdirectories: `(^|/)auth(/|\.[^/]*$)`.
- **2026-05-22**: `orchestrator/lib/agent_runner.py` imported `yaml` but PyYAML wasn't installed. Fixed by adding to requirements.txt.
