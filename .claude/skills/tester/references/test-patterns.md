# Test Patterns

## Testing Pyramid
1. Unit tests (70%): fast, isolated, no I/O
2. Integration tests (20%): API contracts, DB transactions
3. E2E tests (10%): critical user journeys only

## Pattern Catalog

### Pure Functions
- Table-driven tests with input/expected pairs
- No mocking needed

### API Endpoints
- Use `TestClient` (FastAPI) or `supertest` (Express)
- Mock external services with responses library
- Test auth middleware separately

### Database Operations
- Use test database with transactions, rollback after each test
- Factory functions for test data, not static fixtures
- Test migrations forward AND backward

### Error Handling
- Test that exceptions are raised with correct messages
- Test timeout handling
- Test retry logic with mock side effects

## Anti-Patterns
- Testing implementation details (test behavior, not internals)
- Tests that depend on execution order
- Sleeping in tests (use polling with timeout)
- Mocking what you don't own (wrap in adapter)
