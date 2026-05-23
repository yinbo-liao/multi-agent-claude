---
name: improve
description: Invoke after success or failure. Analyzes execution, updates CLAUDE.md rules, and stores learnings in Mem0.
---

## Goal
Continuously improve system performance, code quality, and agent reasoning.

## Phase 1: Retrospective Analysis
1. Read execution logs from `claude-project-knowledge/logs/`
2. Identify patterns:
   - Common failure modes (which agent fails most?)
   - Cost overruns (which tasks exceeded budget?)
   - Quality issues (recurring lint errors?)
   - Security blocks (false positives?)

## Phase 2: Rule Updates
1. Update `CLAUDE.md` with new constraints discovered
2. Update skill `references/` with new patterns
3. Add forbidden patterns to `security-rules.md`
4. Update cost estimates based on actual spend

## Phase 3: Memory Storage
1. Store successful patterns in Mem0:
   ```json
   {
     "task_type": "auth_middleware",
     "approach": "jwt_with_refresh_tokens",
     "cost": "$0.45",
     "quality_score": 9.2,
     "reusable": true
   }
   ```
2. Store failures with root cause:
   ```json
   {
     "task_type": "database_migration",
     "failure": "timeout_on_large_table",
     "fix": "batch_size_1000_with_checkpoint",
     "prevention_rule": "Always chunk migrations >10k rows"
   }
   ```

## Rules
- Never delete existing rules — append and version
- Prioritize high-impact, low-effort improvements
- Test rule changes on a small task before applying globally
