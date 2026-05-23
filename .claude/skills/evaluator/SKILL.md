---
name: evaluate
description: Invoke when all tasks complete. Validates deliverables against original goal and acceptance criteria.
---

## Goal
Confirm the implementation satisfies the original user goal completely.

## Phase 1: Criteria Check
1. Read original goal from `claude-project-knowledge/plans/{id}.json`
2. For each acceptance criterion:
   - Verify implementation exists
   - Verify tests cover the criterion
   - Verify no regressions in existing functionality
3. Check deliverables completeness:
   - All files committed to git
   - Documentation updated
   - No `TODO` or `FIXME` remaining

## Phase 2: Functional Validation
1. Run end-to-end test if applicable
2. Verify API contracts match specification
3. Check UI/UX against requirements (if frontend)
4. Verify performance benchmarks (if specified)

## Phase 3: Decision
- If ALL criteria pass -> approve, mark goal complete
- If ANY criteria fail -> generate repair plan, return to Planner
- Max 3 evaluation cycles before human intervention

## Rules
- Be objective — partial completion = failure
- Document specific gaps with file/line references
- Never approve security-related criteria without Security Agent sign-off
