# Acceptance Criteria

## Criteria Quality Standards
Every acceptance criterion must be:
- **Specific**: names exact behavior expected
- **Measurable**: can be verified by test or inspection
- **Testable**: a test exists or can be written
- **Unambiguous**: no room for interpretation

## Validation Checklist

### Code Completeness
- [ ] All planned files exist on disk
- [ ] All functions have type hints and docstrings
- [ ] No TODO, FIXME, or placeholder comments remain
- [ ] All imports resolve correctly

### Test Coverage
- [ ] Unit tests >= 80% line coverage
- [ ] Integration tests cover all API endpoints
- [ ] All acceptance criteria have corresponding tests
- [ ] No skipped or ignored tests without documented reason

### Functionality
- [ ] Happy path works end-to-end
- [ ] Edge cases handled correctly
- [ ] Error cases return appropriate responses
- [ ] No regressions in existing test suite

### Security
- [ ] Security scan passes with no critical/high issues
- [ ] No hardcoded secrets
- [ ] Input validation on all user-facing endpoints
- [ ] Authentication/authorization enforced where required

## Decision Matrix
| Criteria Met | Tests Pass | Security Clear | Decision |
|-------------|-----------|----------------|----------|
| 100% | Yes | Yes | APPROVE |
| >= 80% | Yes | Yes | CONDITIONAL PASS |
| < 80% | Yes | Yes | REJECT |
| Any | No | Yes | REJECT |
| Any | Any | No | REJECT (security) |
