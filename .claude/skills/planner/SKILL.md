---
name: plan
description: Invoke when user provides a goal, feature request, or asks to 'plan', 'break down', or 'design'. Decomposes goals into structured task lists.
---

## Goal
Produce a structured, executable task list with dependencies, agent assignments, and acceptance criteria.

## Phase 1: Context Discovery
1. Read `CLAUDE.md` for project standards and constraints
2. Search `claude-project-knowledge/` for similar past tasks (Mem0 query)
3. List current project structure with `Glob` to understand codebase
4. Identify tech stack, frameworks, and existing patterns

## Phase 2: Task Decomposition
1. Break goal into 3-8 concrete, atomic tasks
2. Assign each task to the correct agent type:
   - `coder`: Implementation tasks (Write, Edit)
   - `tester`: Validation tasks (Bash pytest/jest)
   - `reviewer`: Quality gates (Read, Grep)
   - `security`: Risk assessment (Read, Grep)
3. Define dependencies (DAG — which tasks block others)
4. Set acceptance criteria for each task (measurable, testable)

## Phase 3: Output Format
Return a JSON task list:
```json
{
  "goal": "original user goal",
  "tasks": [
    {
      "id": "T1",
      "agent": "coder",
      "description": "implement auth middleware",
      "dependencies": [],
      "acceptance": "middleware rejects unauthenticated requests with 401",
      "estimated_cost": "$0.30",
      "model": "claude-sonnet-4-6"
    }
  ],
  "parallel_groups": [["T1", "T2"], ["T3"]],
  "total_estimated_cost": "$1.50"
}
```

## Rules
- NEVER execute code — this is read-only planning
- If goal is ambiguous, ask 1-2 clarifying questions maximum
- Reuse existing patterns found in codebase
- Flag high-risk tasks for security agent pre-review
- Store plan in `claude-project-knowledge/plans/{timestamp}.json`
