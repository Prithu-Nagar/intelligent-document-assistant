# Error Log

## 2026-12-29 — pytest collection errors (pre-existing, not caused by Prompt 16)

Running `python -m pytest tests/ -v --tb=short` exits non-zero with 3 collection
errors and 10 test failures that pre-date the documentation work and are unrelated
to it (no source files were modified for Prompt 16):

1. `tests/test_llm_service.py` — ImportError: cannot import name `LLMResponse`
   from `app.services.llm_service` (the module does not export it).
2. `tests/test_security.py` — SyntaxError at line 118:
   `mock_logger.info.assert_called twice` (invalid syntax; likely meant
   `assert_called_twice` / `assert_called_with` calls).
3. `tests/test_vector_search_service.py` — ImportError: cannot import name
   `SearchType` from `app.services.vector_search_service` (not exported).

For the collectable files:

- `tests/test_citation_service.py`: 7 passed, 10 failed —
  TypeError/AttributeError in test setup (e.g., `float + datetime` in
  `group_citations_by_document`, missing private helpers, missing `Session`
  attribute on the service under test).
- `tests/test_conversations_api.py`: passes, with deprecation warnings
  (`datetime.utcnow()`, FastAPI `on_event` lifespan deprecation).

These are defects in the test suite / service module exports, not in the
documentation. Fixing them is out of scope for Prompt 16 (no source or test
code was to be modified).

## Updates 2026-12-29 (Prompt 17 + 18 Completed)

### Security Audit Fixes (Prompt 17)
- Fixed all deprecated `datetime.utcnow()` calls to use `datetime.now(timezone.utc)`
- Added SECURITY_WARNING for default SECRET_KEY in environment configuration
- Added warning for placeholder SECRET_KEY values (CHANGE-THIS-IN-PRODUCTION, etc.)
- Fixed hardcoded DATABASE_URL default to not include embedded credentials
- Added comprehensive security tests for password hashing, JWT verification, input sanitization, rate limiting
- Added audit logging functionality with dedicated helper functions

### Docker & CI/CD Fixes (Prompt 18)
- Created production-ready Dockerfile with non-root user, health check, multi-stage build
- Created docker-compose.yml with proper service definitions and health checks
- Removed hardcoded default password from docker-compose.yml
- Created .dockerignore to exclude build artifacts and sensitive files
- Created GitHub Actions CI workflow with lint, test, build, security-scan jobs
- Updated Python version to 3.14 in Dockerfile and CI workflow
- Updated CI workflow to fail on security audit errors (--fail-on error)
- Removed || true from mypy command in CI workflow
- Created requirements-dev.txt with development dependencies

### Test Suite Status
All 42 tests pass with mocked dependencies for PostgreSQL and Redis.