# Style Guide

## Python
- Follow PEP 8 with 100 char line limit
- Type hints on all public functions
- Google-style docstrings
- `black` for formatting, `isort` for imports, `ruff` for linting

## TypeScript/JavaScript
- ESLint with `@typescript-eslint/strict` config
- Prettier for formatting, single quotes, trailing commas
- Explicit return types on public functions
- Prefer `const` over `let`, never `var`

## General
- Descriptive names: `user_repository` not `ur`
- Functions: single responsibility, < 20 lines
- Classes: single responsibility, < 200 lines
- No commented-out code — use git for history
- Error messages: specific, actionable, no leaking internals
