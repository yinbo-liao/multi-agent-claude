# Planning Patterns

## Pattern Catalog

### Greenfield Project
- Start with architecture design before task breakdown
- Identify core abstractions first
- Use iterative delivery: MVP -> enhance -> polish

### Feature Addition
- Map existing interfaces before writing new code
- Prefer composition over modification of existing modules
- Add feature flags for gradual rollout

### Bug Fix
- Reproduce bug first (write failing test)
- Root cause analysis before fix
- Check for similar bugs in related code paths

### Refactoring
- Ensure test coverage before refactoring
- Make one change at a time, verify tests
- Keep PRs small and reviewable

## Anti-Patterns
- Over-engineering: don't build for hypothetical future requirements
- Analysis paralysis: limit planning to 3 iterations max
- Skipping dependencies: always declare blocking tasks explicitly
