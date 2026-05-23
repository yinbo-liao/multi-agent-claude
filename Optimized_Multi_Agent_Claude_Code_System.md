# Enterprise Multi-Agent Claude Code System for Web Application Development
## Integrated Solution: claude-code-setup Plugin + Security Hooks + Skills + MCP + Subagents + Agent Teams

**Version:** 2.0 | **Date:** 2026-05-23 | **Scope:** Production-ready enterprise web development

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Architecture Overview](#2-architecture-overview)
3. [Phase 0: One-Command Setup with claude-code-setup Plugin](#3-phase-0-one-command-setup-with-claude-code-setup-plugin)
4. [Project Constitution: Tiered CLAUDE.md](#4-project-constitution-tiered-claudemd)
5. [Security: Multi-Layer Defense (3-Tier Hooks)](#5-security-multi-layer-defense-3-tier-hooks)
6. [Skills: Reusable Capabilities (2026 Framework)](#6-skills-reusable-capabilities-2026-framework)
7. [MCP Servers: External Tool Integration](#7-mcp-servers-external-tool-integration)
8. [Subagent System: Role Isolation](#8-subagent-system-role-isolation)
9. [Agent Teams: Parallel Execution](#9-agent-teams-parallel-execution)
10. [Plugin Distribution & Marketplace](#10-plugin-distribution--marketplace)
11. [Automations & Custom Commands](#11-automations--custom-commands)
12. [Complete Directory Structure](#12-complete-directory-structure)
13. [CI/CD Integration: GitHub Actions](#13-cicd-integration-github-actions)
14. [Phased Implementation Roadmap](#14-phased-implementation-roadmap)
15. [Team Collaboration & Version Control](#15-team-collaboration--version-control)
16. [Maintenance & Evolution](#16-maintenance--evolution)
17. [Conclusion](#17-conclusion)

---

## 1. Executive Summary

This guide merges the **official `claude-code-setup` plugin** (Anthropic-maintained project scaffolding tool) with a **hardened multi-agent security architecture** to create an enterprise-grade AI development environment for web applications.

**Key Integration Points:**
- `claude-code-setup` provides **automated project scanning** and baseline configuration generation
- Custom **security hooks** (PreToolUse/PostToolUse) enforce zero-trust policies beyond the plugin's defaults
- **Skills** encode domain-specific expertise (API design, database migrations) as reusable, version-controlled assets
- **MCP servers** connect to external systems (Jira, PostgreSQL, GitHub) with read-only or audited access
- **Subagents** provide role isolation (frontend-dev, backend-dev, security-auditor) with filesystem restrictions
- **Agent Teams** enable parallel execution of multiple subagents with mailbox communication

**Result:** A predictable, auditable, and highly efficient AI development environment that scales from individual developers to enterprise teams.

---

## 2. Architecture Overview

The system is built on six core pillars:

| Pillar | Purpose | 2026 Enhancement |
|--------|---------|-----------------|
| **CLAUDE.md** | Immutable project rules | 3-tier architecture (User/Project/Subdirectory) |
| **Hooks** | Enforce safety & audit | 3 handler types (Command/Prompt/Agent), 12 lifecycle events |
| **Skills** | Domain-specific expertise | YAML frontmatter, Skill tool invocation, progressive loading |
| **MCP** | External tool integration | streamable-http transport, 1000+ public servers |
| **Subagents** | Role isolation | YAML frontmatter in `.claude/agents/`, worktree isolation |
| **Agent Teams** | Parallel execution | 2-16 concurrent agents, tmux/iTerm2 split panes, shared task list |

All configurations live inside `.claude/` and are version-controlled.

```
┌─────────────────────────────────────────────────────────────┐
│                    PROJECT ROOT (Your Repo)                  │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐ │
│  │  CLAUDE.md  │  │  .claude/   │  │  .claude-plugin/    │ │
│  │  (Dispatcher│  │  ├── skills/ │  │  (Plugin Manifest)  │ │
│  │   + Context)│  │  ├── agents/ │  │                     │ │
│  │             │  │  ├── hooks/  │  │                     │ │
│  │             │  │  ├── plugins/│  │                     │ │
│  │             │  │  └── commands│  │                     │ │
│  └─────────────┘  └─────────────┘  └─────────────────────┘ │
│         │                                                    │
│         ▼                                                    │
│  ┌────────────────────────────────────────────────────────┐ │
│  │              AGENT TEAMS ORCHESTRATION                  │ │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌────────┐ │ │
│  │  │Governor  │  │ Frontend │  │ Backend  │  │Security│ │ │
│  │  │ (Lead)   │  │  Agent   │  │  Agent   │  │ Auditor│ │ │
│  │  └────┬─────┘  └────┬─────┘  └────┬─────┘  └───┬────┘ │ │
│  │       │             │             │             │      │ │
│  │       └─────────────┴──────┬──────┴─────────────┘      │ │
│  │                            │                           │ │
│  │                     Shared Task List                   │ │
│  │                     (tmux / IPC)                       │ │
│  └────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

---

## 3. Phase 0: One-Command Setup with claude-code-setup Plugin

The `claude-code-setup` plugin is an **official Anthropic-maintained tool** that analyzes your codebase and recommends tailored Claude Code configurations. It serves as the **foundation** for the multi-agent system.citeweb_search:20#4web_search:20#8

### 3.1 Installation & Initialization

```bash
# Install the official setup plugin from Anthropic's marketplace
/plugin install claude-code-setup@claude-plugins-official

# Run the interactive setup wizard
/claude-code-setup init
```

### 3.2 What claude-code-setup Does

The plugin performs automated project analysis:citeweb_search:20#12

1. **Scans project structure** (package.json, Dockerfile, framework detection)
2. **Suggests tailored CLAUDE.md** based on tech stack (React, Node, Python, etc.)
3. **Recommends skills** for detected frameworks (api-design for Express, db-migration for Prisma)
4. **Proposes MCP servers** (PostgreSQL MCP for Prisma projects, GitHub MCP for repos)
5. **Creates `.claude/` skeleton** with hooks, skills, and subagent templates
6. **Generates security baseline** with forbidden patterns for detected stack

### 3.3 Value Assessment: Should You Use claude-code-setup?

| Aspect | claude-code-setup Alone | claude-code-setup + Custom Multi-Agent | Recommendation |
|--------|------------------------|----------------------------------------|----------------|
| **Setup Time** | 5 minutes | 2-3 days initial, then automated | Use plugin for baseline, customize for enterprise |
| **Security** | Basic patterns (rm -rf, sudo) | 3-tier hooks (Command/Prompt/Agent), secret scanning, path isolation | **Essential** for production |
| **Role Separation** | None | Subagents with filesystem restrictions | **Essential** for teams >3 people |
| **Parallel Execution** | None | Agent Teams (2-16 concurrent) | **High value** for complex features |
| **Audit Trail** | Basic logging | Full lifecycle (SessionStart to SessionEnd), structured JSON | **Essential** for compliance |
| **Cost Control** | None | Per-agent caps, model selection (Haiku/Sonnet/Opus) | **Essential** for budget management |
| **Plugin Distribution** | Manual copy | GitHub marketplace, /plugin install | **Essential** for team scaling |

**Verdict:** The `claude-code-setup` plugin is **valuable as a starting point** but insufficient for enterprise use. It provides a working baseline in 5 minutes, but the custom multi-agent system adds the security, auditability, and cost controls required for professional development. **Use both:** start with the plugin, then layer on the hardened architecture.

### 3.4 Post-Setup Hardening

After running `/claude-code-setup init`, apply these enhancements:

```bash
# 1. Add custom security hooks (beyond plugin defaults)
cp .claude/hooks/security_firewall.sh .claude/hooks/security_firewall_enhanced.sh
# Edit to add Prompt and Agent handlers

# 2. Add multi-agent subagents
mkdir -p .claude/agents/
cp templates/governor.agent.md .claude/agents/governor.md
cp templates/frontend-dev.agent.md .claude/agents/frontend-dev.md
cp templates/backend-dev.agent.md .claude/agents/backend-dev.md
cp templates/security-auditor.agent.md .claude/agents/security-auditor.md

# 3. Add cost control settings
cat >> .claude/settings.json << 'EOF'
{
  "costControls": {
    "maxTurnsPerAgent": 25,
    "maxSessionTime": 1800,
    "costCap": {
      "haiku": 0.50,
      "sonnet": 2.00,
      "opus": 5.00
    }
  }
}
EOF

# 4. Enable Agent Teams (experimental)
export CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1
```

---

## 4. Project Constitution: Tiered CLAUDE.md

The `claude-code-setup` plugin generates a basic CLAUDE.md. For enterprise use, implement the **3-tier architecture**:citeweb_search:20#0

### 4.1 Tier 1: User-Level CLAUDE.md (~/.claude/CLAUDE.md)

```markdown
# User-Level CLAUDE.md
# Applies to ALL projects, ALL sessions

## Global Aliases
- /compact → Compact context to free tokens
- /review → Run security-auditor subagent on current changes
- /plan → Invoke planner skill for task decomposition

## Global Security
- NEVER share API keys in chat
- ALWAYS confirm destructive operations
- PREFERRED_MODEL: claude-sonnet-4.6 (balance of speed/quality)
```

### 4.2 Tier 2: Project-Level CLAUDE.md (./CLAUDE.md)

```markdown
# CLAUDE.md — Web Application Constitution

## Project Identity
- Type: Monorepo (frontend + backend)
- Frontend: React 18 + TypeScript + Tailwind + Vite
- Backend: Node.js + Express + Prisma (PostgreSQL)
- Testing: Jest + React Testing Library + Supertest
- Infrastructure: Docker + GitHub Actions

## Security (MANDATORY)
- NEVER write secrets – use .env files
- NEVER run `DROP DATABASE` or `rm -rf /`
- Protected paths: `/etc`, `~/.ssh`, `prisma/migrations`, `.env.production`
- Protected env vars: `NODE_ENV=production` → block all destructive commands

## Code Quality
- ESLint + Prettier must pass before commit
- Every API endpoint needs OpenAPI annotation
- React components must pass axe accessibility checks
- Test coverage ≥ 80% for new code

## Web Conventions
- State management: Zustand (no prop drilling)
- API calls: `fetch` with retry & timeout
- Error boundaries on every route
- CSS Modules (no global styles)

## Multi-Agent Rules
- Governor confirms plans before execution
- Planner is read-only (no Edit/Write/Bash)
- Coder uses TDD-first (tests before implementation)
- Security agent blocks dangerous patterns
- Max turns: 25 | Max time: 1800s | Cost caps enforced
```

### 4.3 Tier 3: Subdirectory CLAUDE.md (./frontend/CLAUDE.md)

```markdown
# Frontend-Specific Rules

## Scope
- Read/Write only in /frontend and /shared
- NEVER touch /backend, /prisma, or /docs

## Standards
- React 18 functional components with TypeScript
- Include .test.tsx for every component
- WCAG 2.1 AA compliance required
- Use React.memo for expensive renders
- Prefer composition over inheritance

## Process
1. Read component requirements
2. Check existing patterns in /frontend/components
3. Write test first (TDD)
4. Implement component
5. Run npm run lint and npm test
6. Report results to parent agent
```

---

## 5. Security: Multi-Layer Defense (3-Tier Hooks)

The `claude-code-setup` plugin provides basic security hooks. Enhance with **3 handler types**:citeweb_search:20#9

### 5.1 Handler Type Comparison

| Handler | Complexity | Best For | Example |
|---------|-----------|----------|---------|
| **Command** | Simple | Regex pattern matching, linting, formatting | Block `rm -rf`, run prettier |
| **Prompt** | Moderate | Semantic analysis, context-aware decisions | "If edit modifies auth, DENY" |
| **Agent** | Advanced | Cross-file verification, deep security scans | Spawn security-auditor subagent |

### 5.2 Complete Security Configuration (.claude/settings.json)

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "handler": {
          "type": "command",
          "command": "bash",
          "args": [".claude/hooks/security_firewall.sh"]
        }
      },
      {
        "matcher": "Edit|Write",
        "handler": {
          "type": "prompt",
          "prompt": "Review this file operation: $ARGUMENTS. If it modifies auth, payment, or infrastructure configs, DENY. If it writes secrets or API keys, DENY. Otherwise APPROVE."
        }
      },
      {
        "matcher": "Write",
        "handler": {
          "type": "agent",
          "agent": "security-auditor",
          "prompt": "Scan the file content in $ARGUMENTS for hardcoded secrets, SQL injection patterns, XSS vulnerabilities. Return BLOCK if any found, otherwise PASS."
        }
      }
    ],
    "PostToolUse": [
      {
        "matcher": "Edit|Write",
        "handler": {
          "type": "command",
          "command": "bash",
          "args": [".claude/hooks/audit_logger.sh"]
        }
      },
      {
        "matcher": "Edit|Write",
        "handler": {
          "type": "command",
          "command": "npx",
          "args": ["prettier", "--write", "$FILEPATH"]
        }
      }
    ],
    "SessionEnd": [
      {
        "handler": {
          "type": "command",
          "command": "bash",
          "args": [".claude/hooks/session_archive.sh"]
        }
      }
    ],
    "SubagentStop": [
      {
        "handler": {
          "type": "command",
          "command": "bash",
          "args": [".claude/hooks/subagent_validator.sh"]
        }
      }
    ]
  }
}
```

### 5.3 Enhanced Security Firewall Script

```bash
#!/bin/bash
# .claude/hooks/security_firewall.sh
# Enhanced version with JSON structured output

INPUT_JSON=$(cat)

# Dangerous command patterns
FORBIDDEN_COMMANDS=(
  "rm -rf /"
  "DROP DATABASE"
  "ALTER DATABASE"
  "sudo"
  "chmod 777"
  ":(){ :|:& };:"
  "curl .* | sh"
  "wget .* | bash"
  "eval\("
  "exec\("
)

# Protected paths
FORBIDDEN_PATHS=(
  "/etc"
  "/root"
  "~/.ssh"
  ".env.production"
  "prisma/migrations"
)

# Check Bash commands
if echo "$INPUT_JSON" | grep -q '"tool_name":"Bash"'; then
  CMD=$(echo "$INPUT_JSON" | jq -r '.params.command')
  for pattern in "${FORBIDDEN_COMMANDS[@]}"; do
    if [[ "$CMD" =~ $pattern ]]; then
      echo '{"block":true,"reason":"Forbidden pattern: '"$pattern"'","severity":"critical"}'
      exit 2
    fi
  done
fi

# Check file operations
if echo "$INPUT_JSON" | grep -qE '"tool_name":"(Edit|Write)"'; then
  FILE=$(echo "$INPUT_JSON" | jq -r '.params.file_path')
  for forbidden in "${FORBIDDEN_PATHS[@]}"; do
    if [[ "$FILE" == *"$forbidden"* ]]; then
      echo '{"block":true,"reason":"Protected path: '"$forbidden"'","severity":"high"}'
      exit 2
    fi
  done

  # Secret detection
  CONTENT=$(echo "$INPUT_JSON" | jq -r '.params.content // .params.old_string // ""')
  if echo "$CONTENT" | grep -qE "(password|passwd|pwd|api_key|secret)\s*=\s*['"][^'"]+['"]"; then
    echo '{"block":true,"reason":"Hardcoded secret detected","severity":"critical"}'
    exit 2
  fi
fi

# Environment check
if [[ "$NODE_ENV" == "production" ]]; then
  echo '{"block":true,"reason":"Production environment detected","severity":"critical"}'
  exit 2
fi

echo '{"block":false,"reason":"Passed security checks"}'
exit 0
```

### 5.4 Audit Logger with Structured Output

```bash
#!/bin/bash
# .claude/hooks/audit_logger.sh

INPUT_JSON=$(cat)
TIMESTAMP=$(date -Iseconds)
SESSION_ID="${CLAUDE_SESSION_ID:-unknown}"

# Structured JSON log entry
LOG_ENTRY=$(cat <<EOF
{
  "timestamp": "$TIMESTAMP",
  "session_id": "$SESSION_ID",
  "event": "PostToolUse",
  "tool": $(echo "$INPUT_JSON" | jq -r '.tool_name // "unknown"'),
  "params": $(echo "$INPUT_JSON" | jq -r '.params // {}'),
  "status": "completed"
}
EOF
)

echo "$LOG_ENTRY" >> .claude/audit.jsonl
exit 0
```

---

## 6. Skills: Reusable Capabilities (2026 Framework)

Skills in 2026 use **YAML frontmatter**, the `Skill` tool, and **progressive context loading**. They run in the same session as the parent (unlike subagents which have isolated context).citeweb_search:20#0

### 6.1 Skill Frontmatter Fields

| Field | Required | Type | Description |
|-------|----------|------|-------------|
| `name` | Recommended | string | Display name (64 chars max) |
| `description` | Recommended | string | When to use the skill (1024 chars) |
| `model` | No | string | Model alias: `opus`, `sonnet`, `haiku` |
| `context` | No | string | `fork` to run in subagent context |
| `agent` | No | string | Subagent type: `Explore`, `Plan`, `general-purpose` |
| `allowed-tools` | No | string | Tools available without approval |
| `user-invocable` | No | boolean | `false` to hide from `/` menu |
| `disable-model-invocation` | No | boolean | `true` to prevent auto-loading |

### 6.2 Production Skill: api-design

```markdown
---
name: api-design
description: Invoke when asked to create a REST endpoint, API route, or backend service. Enforces OpenAPI 3.0, authentication, rate-limiting, and testing standards.
model: sonnet
allowed-tools: Read, Glob, Grep, Bash(npm run:*)
---

## Goal
Design and implement production-ready REST endpoints.

## Standards
1. **OpenAPI 3.0**: Every endpoint must include OpenAPI annotations
2. **Authentication**: Require JWT or API key
3. **Rate Limiting**: Include X-RateLimit-* headers
4. **UUIDs**: Never expose internal database IDs
5. **Testing**: Write Supertest integration tests
6. **Validation**: Use Zod for request/response validation

## Rules
- HTTP status codes: 200, 201, 400, 401, 403, 404, 429, 500
- Pagination for lists: limit, offset, total_count
- Consistent error format: { "error": "...", "code": "...", "details": {} }
- Never expose stack traces to clients
```

### 6.3 Production Skill: db-migration

```markdown
---
name: db-migration
description: Invoke when database schema changes are needed. Enforces safe migration practices with dry-run and rollback support.
model: sonnet
allowed-tools: Read, Glob, Bash(prisma migrate:*)
---

## Goal
Create safe, reversible database migrations with zero downtime.

## Process
1. **Analyze Impact**: Read /prisma/schema.prisma
2. **Dry Run**: `prisma migrate dev --create-only`
3. **Review**: Check for destructive operations (DROP COLUMN, DROP TABLE)
4. **Safe Operations**:
   - Add columns: DEFAULT values or nullable
   - Rename: Add new column, backfill, deprecate old
   - Delete: Soft delete first (add deleted_at)
5. **Rollback Plan**: Write rollback steps, test on staging
6. **Apply**: `prisma migrate dev` only after approval

## Rules
- NEVER delete /prisma/migrations
- NEVER run `prisma migrate reset` in production
- Always backup before destructive migrations
- Include `@@index` for new foreign keys
```

### 6.4 Production Skill: security-scan

```markdown
---
name: security-scan
description: Invoke for security audits. Scans code for vulnerabilities, secrets, and compliance issues.
model: opus
context: fork
agent: security-auditor
user-invocable: true
disable-model-invocation: false
---

## Goal
Identify security vulnerabilities and provide actionable remediation.

## Checks
1. **Secrets**: Hardcoded API keys, passwords, tokens
2. **Injection**: SQL injection, XSS, command injection
3. **Auth**: Missing authentication, weak JWT configs
4. **Dependencies**: Known CVEs in package.json
5. **Config**: Insecure defaults, debug modes, CORS issues
6. **Compliance**: GDPR, PII exposure, sensitive data logging

## Output Format
```json
{
  "scan_id": "uuid",
  "timestamp": "ISO-8601",
  "findings": [
    {
      "severity": "critical|high|medium|low",
      "category": "secrets|injection|auth|dependency|config|compliance",
      "file": "path/to/file",
      "line": 42,
      "message": "Description",
      "remediation": "How to fix"
    }
  ],
  "summary": { "critical": 0, "high": 0, "medium": 0, "low": 0, "pass": true }
}
```

## Rules
- Be strict — false positives are better than missed vulnerabilities
- Cite specific file paths and line numbers
- Provide actionable remediation steps
```

---

## 7. MCP Servers: External Tool Integration

MCP servers connect Claude to external systems. In 2026, use `streamable-http` transport (replaces deprecated SSE).citeweb_search:20#2

### 7.1 Recommended MCP Servers for Web Dev

| Server | Purpose | Install Command |
|--------|---------|----------------|
| **GitHub** | PR reviews, issue triage | `claude mcp add github -s user -- npx -y @modelcontextprotocol/server-github` |
| **PostgreSQL** | Schema exploration, queries | `claude mcp add postgres -s user -- npx -y @modelcontextprotocol/server-postgres` |
| **Puppeteer** | Browser automation, screenshots | `claude mcp add puppeteer -s user -- npx -y @modelcontextprotocol/server-puppeteer` |
| **Brave Search** | Real-time research | `claude mcp add brave -s user -- npx -y @modelcontextprotocol/server-brave-search` |
| **Context7** | Documentation accuracy | `claude mcp add context7 -s user -- npx -y @modelcontextprotocol/server-context7` |

### 7.2 MCP Configuration (.mcp.json)

```json
{
  "mcpServers": {
    "github": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-github"],
      "env": { "GITHUB_PERSONAL_ACCESS_TOKEN": "${GITHUB_TOKEN}" }
    },
    "postgres": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-postgres"],
      "env": {
        "POSTGRES_HOST": "localhost",
        "POSTGRES_PORT": "5432",
        "POSTGRES_DB": "myapp_dev",
        "POSTGRES_USER": "${DB_USER}",
        "POSTGRES_PASSWORD": "${DB_PASSWORD}"
      }
    },
    "puppeteer": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-puppeteer"]
    }
  }
}
```

---

## 8. Subagent System: Role Isolation

Subagents have **isolated context windows** and optional **worktree filesystem isolation**. They are defined with YAML frontmatter in `.claude/agents/<name>.md`.citeweb_search:20#0

### 8.1 Subagent: frontend-dev

```markdown
---
name: frontend-dev
description: Frontend architect specializing in React, TypeScript, and accessibility. Read-only exploration in /src; defers edits to parent.
model: sonnet
tools:
  - Read
  - Glob
  - Grep
  - Bash(npm run:lint, npm run:test)
  - TodoWrite
---

# Frontend Subagent Constitution

## Scope
- Workspace: /frontend and /tests/frontend
- CANNOT write to /backend, /prisma, /docs

## Standards
- React 18 functional components with TypeScript
- CSS Modules (no global styles)
- WCAG 2.1 AA compliance
- Include .test.tsx for every component
- Zustand for state (no prop drilling)
- Error boundaries on every route

## Process
1. Read requirements
2. Check patterns in /frontend/components
3. Write test first (TDD)
4. Implement component
5. Run npm run lint and npm test
6. Report results to parent

## Rules
- NEVER use inline styles
- NEVER skip accessibility checks
- ALWAYS handle loading and error states
```

### 8.2 Subagent: backend-dev

```markdown
---
name: backend-dev
description: Backend engineer for Node.js/Express/Prisma APIs. Read-only in /api and /prisma; defers edits to parent.
model: sonnet
tools:
  - Read
  - Glob
  - Grep
  - Bash(npm run:test, docker-compose:*)
  - TodoWrite
---

# Backend Subagent Constitution

## Scope
- Workspace: /api and /prisma
- CANNOT write to /src or /tests/frontend

## Standards
- Express + TypeScript strict mode
- Prisma ORM with PostgreSQL
- OpenAPI 3.0 annotations
- JWT auth with refresh tokens
- Rate limiting on public endpoints
- Input validation with Zod

## Rules
- NEVER expose raw database errors
- ALWAYS validate input before processing
- Use transactions for multi-step operations
- Log security events (failed auth, suspicious patterns)
```

### 8.3 Subagent: security-auditor

```markdown
---
name: security-auditor
description: Security specialist. Read-only across entire codebase. NEVER writes files or executes commands.
model: opus
tools:
  - Read
  - Glob
  - Grep
  - TodoWrite
---

# Security Auditor Constitution

## Scope
- Read-only access to entire codebase
- NEVER write files or execute commands
- Only report findings

## Checks
1. Secrets: Hardcoded keys, passwords, tokens
2. Injection: SQLi, XSS, command injection, path traversal
3. Auth: Missing auth, weak JWT, exposed endpoints
4. Dependencies: Known CVEs (npm audit)
5. Config: Insecure defaults, debug modes, CORS
6. Compliance: GDPR, PII, sensitive data logging

## Output
JSON format with severity, category, file, line, message, remediation

## Rules
- Be strict — false positives > missed vulnerabilities
- Cite specific file paths and line numbers
- Provide actionable remediation
- Report even if zero findings
```

### 8.4 Launching Subagents

```bash
# Via Task tool (parent spawns subagent)
Task: "Create user profile page with avatar upload. Use frontend-dev subagent."

# Via slash command (if user-invocable: true)
/frontend-dev: "Build responsive navigation with mobile hamburger menu"

# With worktree isolation (filesystem separation)
Task: "Refactor authentication middleware. Use backend-dev subagent with isolation: worktree."
```

---

## 9. Agent Teams: Parallel Execution

Agent Teams enable **2-16 concurrent agents** with mailbox communication and shared task lists. This is the most powerful 2026 feature for complex multi-file features.citeweb_search:20#4

### 9.1 When to Use Agent Teams vs Subagents

| Scenario | Use | Why |
|----------|-----|-----|
| Simple sequential task | Single session | Cost-efficient |
| Multi-step reasoning | Subagent | Isolated context, focused expertise |
| Parallel feature development | **Agent Teams** | Concurrent frontend + backend + security |
| Complex refactoring | **Agent Teams** | Multiple agents analyze different modules |
| Emergency incident response | **Agent Teams** | Parallel investigation across systems |

### 9.2 Agent Teams Configuration

```bash
# Enable experimental feature
export CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1

# In Claude Code settings
{
  "agentTeams": {
    "enabled": true,
    "maxTeammates": 5,
    "teammateMode": "tmux",
    "communication": "mailbox",
    "sharedTaskList": true
  }
}
```

### 9.3 Parallel Workflow Example

```bash
# Governor agent coordinates parallel work
TeamCreate: "feature-auth-implementation"
  ├─ frontend-dev: "Build login/signup UI components"
  ├─ backend-dev: "Implement /auth/login and /auth/register endpoints"
  └─ security-auditor: "Audit auth flow for OWASP Top 10 vulnerabilities"

# Agents communicate via mailbox
# Shared task list tracks progress
# Governor reviews and integrates results
```

### 9.4 Cost Considerations

Agent Teams use **3-7× more tokens** than a single session. For cost control:
- Use **Haiku** for planning agents ($0.10/task)
- Use **Sonnet** for coding agents ($0.30/task)
- Use **Opus** only for security review and final validation ($1.00/task)
- Set per-agent cost caps in settings.json

---

## 10. Plugin Distribution & Marketplace

Package the entire multi-agent system as a **distributable plugin** for team sharing.citeweb_search:20#6web_search:20#10

### 10.1 Plugin Structure

```
claude-web-dev-enterprise/
├── .claude-plugin/
│   └── plugin.json              # Plugin manifest
├── skills/
│   ├── api-design/
│   │   └── SKILL.md
│   ├── db-migration/
│   │   └── SKILL.md
│   └── security-scan/
│       └── SKILL.md
├── agents/
│   ├── governor.md
│   ├── frontend-dev.md
│   ├── backend-dev.md
│   └── security-auditor.md
├── hooks/
│   ├── security_firewall.sh
│   ├── audit_logger.sh
│   └── session_archive.sh
├── commands/
│   └── build-nav.md
└── README.md
```

### 10.2 Plugin Manifest (plugin.json)

```json
{
  "name": "claude-web-dev-enterprise",
  "description": "Enterprise multi-agent system for web application development with security, testing, and role separation",
  "version": "2.0.0",
  "author": {
    "name": "Your Organization",
    "url": "https://github.com/your-org"
  },
  "license": "MIT",
  "repository": "https://github.com/your-org/claude-web-dev-enterprise",
  "keywords": [
    "claude-code",
    "web-development",
    "multi-agent",
    "security",
    "enterprise"
  ],
  "components": {
    "skills": ["api-design", "db-migration", "security-scan"],
    "agents": ["governor", "frontend-dev", "backend-dev", "security-auditor"],
    "hooks": ["security-firewall", "audit-logger", "session-archive"]
  },
  "settings": {
    "default_model": "claude-sonnet-4.6",
    "max_teammates": 5,
    "auto_compact_threshold": 0.8
  }
}
```

### 10.3 Installation Commands

```bash
# Add marketplace
/plugin marketplace add your-org/claude-web-dev-enterprise

# Install plugin
/plugin install claude-web-dev-enterprise@your-org

# Verify installation
/skills      # Lists installed skills
/agents      # Lists installed agents
/plugins     # Shows active plugins
```

---

## 11. Automations & Custom Commands

### 11.1 Custom Commands

Create `.claude/commands/` for frequently-used operations:citeweb_search:20#0

```markdown
# .claude/commands/build-nav.md
---
description: Build responsive navigation component
---

Build a responsive navigation bar:
- Desktop: horizontal, hover dropdowns
- Mobile: hamburger menu (use Headless UI)
- Highlight current route
- Include accessibility keyboard navigation
- Write .test.tsx with navigation flow tests
```

Usage: `/build-nav`

### 11.2 Automations

```json
{
  "automations": [
    {
      "name": "daily-standup",
      "schedule": "0 9 * * *",
      "command": "bash .claude/automations/daily_standup.sh"
    },
    {
      "name": "dependency-check",
      "schedule": "0 2 * * 1",
      "command": "npm audit --json > .claude/audit/dependency-report.json"
    }
  ]
}
```

---

## 12. Complete Directory Structure

```
my-web-project/
├── CLAUDE.md                          # Project constitution
├── .mcp.json                          # MCP server configurations
├── .github/
│   └── workflows/
│       └── claude-review.yml          # CI/CD pipeline
├── .claude/
│   ├── settings.json                  # Hooks, permissions, automations
│   ├── audit.jsonl                    # Action log (gitignored)
│   ├── CLAUDE.md                      # Subdirectory rules (optional)
│   ├── hooks/
│   │   ├── security_firewall.sh       # PreToolUse: Command handler
│   │   ├── audit_logger.sh            # PostToolUse: logging
│   │   ├── session_archive.sh         # SessionEnd: archive
│   │   └── subagent_validator.sh      # SubagentStop: validation
│   ├── skills/
│   │   ├── api-design/
│   │   │   └── SKILL.md
│   │   ├── db-migration/
│   │   │   ├── SKILL.md
│   │   │   └── create_migration.sh
│   │   └── security-scan/
│   │       └── SKILL.md
│   ├── agents/
│   │   ├── governor.md
│   │   ├── frontend-dev.md
│   │   ├── backend-dev.md
│   │   └── security-auditor.md
│   ├── commands/
│   │   └── build-nav.md
│   ├── automations/
│   │   └── daily-standup.md
│   └── plugins/
│       └── claude-code-setup/         # Official setup plugin
├── src/                               # Frontend source
├── api/                               # Backend source
├── prisma/                            # Database schemas
├── tests/                             # Test files
└── docs/                              # Architecture decisions
```

---

## 13. CI/CD Integration: GitHub Actions

```yaml
name: Claude Code PR Review
on:
  pull_request:
    types: [opened, synchronize]

jobs:
  claude-review:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Setup Claude Code
        run: |
          npm install -g @anthropic-ai/claude-code
          echo "ANTHROPIC_API_KEY=${{ secrets.ANTHROPIC_API_KEY }}" >> $GITHUB_ENV

      - name: Security Audit
        run: |
          claude -p "Run security-auditor subagent on this PR. Check for secrets, injection, and auth issues. Output JSON report."             --output-format json > security-report.json

      - name: Code Quality Check
        run: |
          claude -p "Run frontend-dev and backend-dev subagents to check linting and tests. Report failures."             --output-format json > quality-report.json

      - name: Post PR Comment
        uses: actions/github-script@v7
        with:
          script: |
            const fs = require('fs');
            const security = JSON.parse(fs.readFileSync('security-report.json', 'utf8'));
            const quality = JSON.parse(fs.readFileSync('quality-report.json', 'utf8'));

            const body = `## Claude Code Review Results

            ### Security Audit
            - Critical: ${security.summary.critical}
            - High: ${security.summary.high}
            - Medium: ${security.summary.medium}
            - Pass: ${security.summary.pass ? '✅' : '❌'}

            ### Quality Check
            - Lint: ${quality.lint_pass ? '✅' : '❌'}
            - Tests: ${quality.tests_pass ? '✅' : '❌'}
            - Coverage: ${quality.coverage}%

            ${!security.summary.pass || !quality.lint_pass ? '**Action Required:** Please fix issues before merge.' : '**Ready to merge!**'}`;

            github.rest.issues.createComment({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              body: body
            });
```

---

## 14. Phased Implementation Roadmap

| Phase | Duration | Activities | Deliverable |
|-------|----------|-----------|-------------|
| **0 — Setup** | 1 hour | Install claude-code-setup plugin, run `/claude-code-setup init` | Working baseline |
| **1 — Harden** | 1 day | Add 3-tier security hooks (Command/Prompt/Agent). Test with simulations. | Security gate operational |
| **2 — Skills** | 2 days | Create api-design, db-migration, security-scan skills. Add YAML frontmatter. | Reusable expertise library |
| **3 — Subagents** | 2 days | Build frontend-dev, backend-dev, security-auditor agents. Test Task tool. | Role-separated AI team |
| **4 — MCP** | 2 days | Deploy GitHub + PostgreSQL + Puppeteer MCP servers. Test integrations. | External tool connectivity |
| **5 — Agent Teams** | 2 days | Enable experimental flag. Test parallel frontend + backend + security work. | Parallel execution capability |
| **6 — CI/CD** | 2 days | Set up GitHub Actions with headless mode. Automated PR review pipeline. | Production quality gate |
| **7 — Plugin** | 1 day | Create plugin.json, publish to GitHub, test `/plugin install`. | Distributable package |
| **8 — Team Rollout** | Ongoing | Share plugin, train team, iterate based on feedback. | Team-wide adoption |

---

## 15. Team Collaboration & Version Control

- **Commit the entire `.claude/` folder** (except `audit.jsonl` and local secrets)
- **Use shared CLAUDE.md** for team conventions — everyone gets the same rules
- **Rotate audit logs**: Weekly archiving, monthly deletion (GDPR compliance)
- **Enforce hooks via git hooks**: Add pre-commit hook that runs `claude settings validate`
- **Plugin updates**: Team runs `/plugin update` to get latest security rules and skills
- **Cost monitoring**: Weekly review of per-agent spend, adjust model selection as needed

---

## 16. Maintenance & Evolution

| Frequency | Task |
|-----------|------|
| **Weekly** | Review `.claude/audit.jsonl` — refine forbidden patterns, fix false positives |
| **Bi-weekly** | Update skills based on team retrospectives and new patterns |
| **Monthly** | Rotate API keys, review MCP permissions, update dependency allowlists |
| **Quarterly** | Audit Agent Teams usage, optimize model selection, review cost trends |
| **As needed** | Follow Anthropic's Claude Code changelog for new hook events and features |

---

## 17. Conclusion

By merging the official `claude-code-setup` plugin (for rapid baseline generation) with a hardened multi-agent architecture (for enterprise security and scalability), you create a professional-grade AI development environment.

**The system is:**

- **Safe** — 3-tier hooks block destructive actions before they execute
- **Stable** — Role separation prevents accidental cross-domain changes
- **Productive** — Skills and Agent Teams encode best practices and enable parallel work
- **Auditable** — Full lifecycle logging from SessionStart to SessionEnd
- **Team-ready** — Plugin distribution makes setup a single command for new developers
- **Cost-controlled** — Per-agent caps and strategic model selection keep budgets predictable

**Start with the one-command setup, then layer on the security hooks and subagents. Within two weeks, your team will experience faster, safer, and more predictable AI-assisted development.**

---

*Sources: Anthropic Claude Code Documentation (2026), Claude Code Plugin Reference (2026), Pixelmojo Hooks Architecture (2026), Reddit r/ClaudeCode Community (2026), K21 Academy Skills Framework (2026), DeployHQ MCP Guide (2026)*
