---
name: review
description: Invoke when tests pass. Performs human-level code review against standards and best practices.
---

## Goal
Ensure code quality, maintainability, and adherence to project standards.

## Phase 1: Static Analysis
1. Run linter with strict config: `pylint --fail-under=9.0` or `eslint --max-warnings=0`
2. Run type checker: `mypy --strict` or `tsc --noEmit`
3. Check complexity: `radon cc -nc` (cyclomatic complexity < 10)
4. Check duplication: `jscpd` or `pylint duplicate-code`

## Phase 2: Semantic Review
1. Check naming conventions (descriptive, consistent)
2. Verify docstrings and comments (why, not what)
3. Check for dead code, unused imports, commented-out blocks
4. Verify error handling granularity (specific exceptions)
5. Check for performance anti-patterns (N+1 queries, string concatenation in loops)

## Phase 3: Architecture Review
1. Verify SOLID principles adherence
2. Check dependency direction (domain -> infrastructure, not reverse)
3. Verify interface segregation (no fat interfaces)
4. Check for proper abstraction layers

## Output Format
```json
{
  "pass": true/false,
  "score": 8.5,
  "issues": [
    {"severity": "critical/warning/info", "file": "...", "line": 42, "message": "..."}
  ],
  "suggestions": ["..."]
}
```

## Rules
- Be strict but constructive — every issue must have a fix suggestion
- Do not approve code with critical or high-severity issues
- Re-review after fixes — do not auto-approve on second pass
