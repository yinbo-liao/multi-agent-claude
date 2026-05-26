---
name: reasonix-delegation
description: |
  Govern the delegation of TACTICAL tasks to Reasonix (DeepSeek V4 Flash).
  Ensures cost optimization without quality degradation. All Reasonix output
  must pass through the Reviewer agent before commit.
allowed-tools: Bash, Read, Write
model: claude-sonnet-4-6
---

# Reasonix Delegation Skill

## When to Use
Only for tasks matching ALL criteria:
1. Clear, single-responsibility scope
2. Acceptance criteria are unambiguous
3. No security, auth, or financial logic involved
4. File paths and interfaces are known
5. Expected output is concrete code, not design decisions

## Execution Protocol

### Step 1: Pre-Flight Check
```bash
reasonix doctor
```
If health check fails, abort delegation and use Claude-native execution.

### Step 2: Task Packaging
Format the task for Reasonix headless execution:
```bash
reasonix run "[PRECISE_TASK]" \
  --no-session \
  --preset flash \
  --budget 2.00 \
  --cwd $(pwd)
```

Task description must include:
- File path(s) to modify
- Function signature or interface constraints
- Acceptance criteria (3-5 bullet points)
- Technology stack version (e.g., "React 18 + TypeScript")

### Step 3: Output Capture
Reasonix modifies files directly. Verify changes:
```bash
git diff --stat
git diff HEAD
```

### Step 4: Quality Gate (MANDATORY)
All Reasonix output MUST be reviewed by the Reviewer agent (Opus) before any commit.
Reviewer checks:
- Type safety
- Edge case handling
- Idiomatic patterns
- Security hygiene (even for "safe" tasks)

### Step 5: Cost Logging
After execution, extract cost data:
```bash
reasonix stats ~/.reasonix/transcripts/latest.jsonl
```
Log to CostTracker with provider="deepseek".

## Fallback Rules
- If Reasonix fails (exit code != 0) -> escalate to Coder agent (Sonnet)
- If Reviewer scores < 9/10 -> retry with `--preset pro` or escalate to Coder
- If task ambiguous -> abort and return to Planner (Haiku)

## Task Classification
Tasks are classified by the Governor's Task Router:
- **STRATEGIC** (Claude-only): auth, security, architecture, schema design
- **TACTICAL** (Reasonix-eligible): implementation, testing, refactoring, docs
