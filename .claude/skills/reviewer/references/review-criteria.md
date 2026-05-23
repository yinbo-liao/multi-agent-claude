# Review Criteria

## Scoring Rubric

### Static Quality (40%)
- Lint score >= 9/10
- Type coverage 100%
- Cyclomatic complexity < 10 per function
- No code duplication (DRY)

### Semantic Quality (30%)
- Naming: descriptive, consistent, follows conventions
- Documentation: docstrings explain why, not what
- Error handling: specific exceptions, proper logging
- No dead code, unused imports, or TODO markers

### Architecture (30%)
- SOLID principles followed
- Dependency direction correct (domain <- infrastructure)
- Interfaces segregated, not fat
- Proper abstraction layers

## Severity Levels
- **Critical**: Security vulnerability, data loss risk, system crash
- **High**: Incorrect behavior, significant perf degradation, API break
- **Warning**: Code smell, maintainability issue, minor perf concern
- **Info**: Style nit, naming suggestion, optional improvement

## Pass/Fail Rules
- Fail if any critical issue
- Fail if any high issue without mitigation
- Pass with warnings allowed
- Re-review required after fixes — no auto-approve
