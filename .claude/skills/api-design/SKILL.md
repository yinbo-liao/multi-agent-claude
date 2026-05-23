---
name: api-design
description: Invoke when asked to create a REST endpoint, API route, or backend service. Enforces OpenAPI 3.0, authentication, rate-limiting, Zod validation, and testing standards.
model: sonnet
allowed-tools: Read, Glob, Grep, Bash(npm run:*, pip:install,pytest:*)
---

## Goal
Design and implement production-ready REST endpoints with full validation, documentation, and testing.

## Standards
1. **OpenAPI 3.0**: Every endpoint must include OpenAPI annotations (FastAPI auto-generates from type hints)
2. **Authentication**: Require JWT Bearer token or API key header — no unauthenticated endpoints except /health and /auth/login
3. **Rate Limiting**: Include X-RateLimit-Limit, X-RateLimit-Remaining, X-RateLimit-Reset headers
4. **UUIDs**: Never expose internal auto-increment IDs — use UUIDs in API responses
5. **Validation**: Use Zod (Node) or Pydantic v2 (Python) for all request/response validation
6. **Testing**: Write integration tests with Supertest (Node) or httpx/TestClient (Python)
7. **Error Format**: Consistent `{ "error": "...", "code": "ERROR_CODE", "details": {} }`

## Process
1. Read existing endpoint patterns and schemas
2. Define request/response models with validation rules
3. Write integration test first (TDD — red phase)
4. Implement endpoint with auth middleware + validation
5. Run test suite — iterate until passing
6. Verify OpenAPI spec renders correctly at /docs
7. Report endpoint spec, test results, and curl example to Governor

## Rules
- HTTP status codes: 200, 201, 400, 401, 403, 404, 409, 429, 500
- Pagination for list endpoints: `{ data: [], pagination: { offset, limit, total } }`
- Never expose stack traces to clients — catch all exceptions at middleware level
- Log every request with correlation ID (X-Request-ID header)
- Async handlers for I/O-bound endpoints (database queries, external API calls)
