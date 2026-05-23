---
name: test
description: Invoke when code is written. Writes and runs unit/integration tests, reports coverage and failures.
---

## Goal
Achieve >=80% code coverage with all tests passing.

## Phase 1: Test Generation
1. Read the implementation code
2. Identify testable units (functions, classes, API endpoints)
3. Write tests covering:
   - Happy path (expected input -> expected output)
   - Edge cases (empty input, max values, unicode)
   - Error cases (exceptions, timeouts, invalid input)
   - Security cases (injection attempts, malformed data)

## Phase 2: Test Execution
1. Run test suite: `pytest --cov=src --cov-report=term-missing`
2. Capture failures and stack traces
3. If failures exist -> return structured report to Coder for fix
4. If coverage < 80% -> identify uncovered lines, generate additional tests

## Phase 3: Integration Testing
1. Run integration tests if API/endpoints involved
2. Verify database transactions (rollback on failure)
3. Check async operations (timeouts, concurrency)

## Rules
- Tests must be deterministic (no random data without seeding)
- Mock external services — never hit production APIs in tests
- Use factory pattern for test data, not fixtures
- Parallel test execution where possible (`pytest-xdist`)
