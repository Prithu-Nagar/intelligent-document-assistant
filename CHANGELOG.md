# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

### Added
- Production-ready Dockerfile with non-root user, health check, multi-stage build
- GitHub Actions CI workflow with lint, test, build, security-scan jobs
- Development requirements file (`requirements-dev.txt`) with linting and type checking tools
- `.dockerignore` to exclude build artifacts and sensitive files
- CORS middleware for cross-origin support
- Logging when Redis is unavailable for rate limiting

### Changed
- Updated Python version to 3.14 in Dockerfile and CI workflow
- Default `LLM_PROVIDER` changed from `openai` to `mock` for testing
- `SECRET_KEY` now auto-generates a secure random key if not set (with warning)
- Removed hardcoded credentials from default `DATABASE_URL`

### Fixed
- All deprecated `datetime.utcnow()` calls replaced with `datetime.now(timezone.utc)`
- Test imports updated to match actual module exports
- Security validation warnings for production settings
- `check_rate_limit` function made synchronous for proper testing
