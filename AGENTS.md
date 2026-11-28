# AGENTS.md

# URL Shortener — AI Development Guidelines

## 1. Repository Understanding

Before modifying code:

- Inspect the repository structure.
- Read `SKILLS.md`.
- Read `ARCHITECTURE.md`.
- Examine existing implementations.
- Identify existing dependencies.
- Understand API contracts.
- Inspect database models and migrations.
- Review existing tests.

The existing repository is the source of truth for current implementation.

## 2. Architecture Compliance

- Follow Clean Architecture.
- Maintain domain and infrastructure separation.
- Apply SOLID principles.
- Use appropriate design patterns.
- Prefer composition over unnecessary inheritance.
- Use dependency injection.
- Keep API handlers thin.

Do not introduce abstractions without a clear purpose.

## 3. Low-Level Design

Before implementing significant features:

1. Identify the responsible components.
2. Define class responsibilities.
3. Identify required interfaces.
4. Understand dependency relationships.
5. Define data flow.
6. Consider failure scenarios.
7. Implement using existing architectural conventions.

Avoid creating oversized service classes.

## 4. API Development

- Follow `/api/v1/` versioning.
- Use Pydantic schemas.
- Maintain consistent response contracts.
- Use appropriate HTTP status codes.
- Handle domain exceptions centrally.
- Preserve backward compatibility.

## 5. Database Development

- Use SQLAlchemy Async.
- Use Alembic for schema modifications.
- Respect transaction boundaries.
- Use database constraints for data integrity.
- Avoid N+1 queries.
- Handle concurrent writes correctly.
- Never modify production schemas manually.

## 6. Redis and Caching

- Follow the existing caching abstraction.
- Use cache-aside for URL resolution.
- Implement appropriate TTL handling.
- Invalidate stale entries.
- Handle Redis failures.
- Avoid caching invalid or expired destinations.

## 7. Asynchronous Programming

- Use asynchronous database operations.
- Use asynchronous Redis operations.
- Avoid blocking I/O.
- Manage task cancellation.
- Avoid unbounded background tasks.
- Handle application shutdown cleanly.

## 8. Security

- Validate all external inputs.
- Enforce URL scheme restrictions.
- Prevent unsafe outbound URL fetching.
- Never hardcode secrets.
- Avoid sensitive logging.
- Respect authorization boundaries.
- Consider abuse prevention.

## 9. Testing

For new features:

- Add unit tests.
- Add integration tests where necessary.
- Cover error conditions.
- Test concurrency-sensitive behavior.
- Test database interactions.
- Test cache behavior.
- Run existing relevant tests.

Never remove tests just to make the test suite pass.

## 10. Code Quality

- Use Python type hints.
- Follow existing formatting conventions.
- Keep functions focused.
- Avoid duplicate business logic.
- Handle exceptions explicitly.
- Document complex decisions.
- Avoid unnecessary dependencies.

## 11. Debugging

When investigating failures:

1. Reproduce the issue.
2. Identify the affected component.
3. Inspect relevant logs.
4. Trace the execution path.
5. Identify the root cause.
6. Implement a targeted fix.
7. Add regression tests.
8. Verify the fix.

Avoid speculative modifications.

## 12. Documentation

Update relevant documentation when:

- API contracts change.
- Architecture changes.
- New dependencies are introduced.
- Database structures change.
- New configuration variables are required.

Keep `SKILLS.md` and `ARCHITECTURE.md` consistent with significant architectural decisions.

## 13. Git Practices

- Keep changes focused.
- Avoid modifying unrelated files.
- Do not overwrite user changes.
- Review diffs before finishing.
- Never commit secrets.
- Use meaningful commit messages when requested.

## 14. Final Verification

Before completing an implementation:

- Run relevant tests.
- Run configured linting.
- Run configured type checking.
- Verify migrations where applicable.
- Review changed files.
- Check for regressions.

Never claim that a command or test succeeded unless it was actually executed.

## 15. Final Reporting

Provide:

- Implementation summary.
- Files created or modified.
- Architectural decisions.
- Tests executed.
- Test results.
- Known limitations.
- Required configuration changes.

The objective is to maintain a production-quality, maintainable, secure, and scalable URL Shortener.