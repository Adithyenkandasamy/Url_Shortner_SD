---
name: url-shortener-engineering
description: Comprehensive engineering knowledge for designing, developing, testing, maintaining, and scaling a production-grade URL Shortener using modern backend engineering principles, HLD, LLD, SOLID, and design patterns.
---

# URL Shortener — Engineering Skills

## 1. Software Architecture

The application follows Clean Architecture principles with clearly separated responsibilities.

### Architectural Principles

- Separation of Concerns
- Dependency Inversion
- Dependency Injection
- Single Responsibility
- Modular Design
- Domain-Driven Design fundamentals
- Infrastructure Independence

### Application Layers

| Layer | Responsibility |
|---|---|
| Presentation | FastAPI routes and HTTP handling |
| Application | Use cases and business orchestration |
| Domain | Entities, interfaces, and business rules |
| Infrastructure | Database, Redis, and external integrations |
| Core | Configuration, logging, and application lifecycle |

The domain layer must not depend on infrastructure implementations.

## 2. High-Level Design (HLD)

HLD describes the overall system architecture and interactions between major components.

### Core Components

1. API Layer
2. URL Management Service
3. Redirect Service
4. PostgreSQL Database
5. Redis Cache
6. ID Generation Component
7. Analytics Event Publisher
8. Background Event Consumer

### URL Creation Flow

```text
Client
  |
  v
FastAPI
  |
  v
URL Management Service
  |
  v
URL Validation
  |
  v
ID Generator
  |
  v
Base62 Encoder
  |
  v
URL Repository
  |
  v
PostgreSQL
  |
  v
Redis Cache
  |
  v
Response
```

### Redirect Flow

```text
Client
  |
  v
GET /{short_code}
  |
  v
Redirect Service
  |
  v
Redis Lookup
  |
  +---- Cache Hit
  |        |
  |        v
  |    Validate Expiry
  |
  +---- Cache Miss
           |
           v
       PostgreSQL
           |
           v
       Cache Update
           |
           v
     Validate Expiry
           |
           v
      HTTP 302 Redirect
           |
           v
     Analytics Event
```

## 3. Low-Level Design (LLD)

LLD defines individual classes, interfaces, responsibilities, and interactions.

### Core Domain Components

| Component | Responsibility |
|---|---|
| ShortURL | Represents a shortened URL |
| ClickEvent | Represents a redirect event |
| URLValidator | Validates destination URLs |
| Base62Encoder | Encodes and decodes identifiers |
| IDGenerator | Allocates unique identifiers |
| URLRepository | Defines persistent URL operations |
| CacheRepository | Defines cache operations |
| EventPublisher | Defines event publishing |
| URLService | Coordinates URL creation |
| RedirectService | Resolves short codes |
| AnalyticsService | Processes click analytics |

### Interface Design

Define infrastructure-independent interfaces:

- URLRepository
- CacheRepository
- IDGenerator
- EventPublisher
- AnalyticsRepository

Concrete implementations belong in the infrastructure layer.

### Object-Oriented Design

Apply:

- Encapsulation for domain state.
- Abstraction for infrastructure dependencies.
- Polymorphism for interchangeable implementations.
- Composition for service construction.
- Explicit contracts for interfaces.

### SOLID Principles

**Single Responsibility Principle**

Each class should have one primary reason to change.

Example: URL validation should not be responsible for database persistence.

**Open/Closed Principle**

Components should support extension without unnecessary modification.

Example: Different ID generation strategies should implement a common interface.

**Liskov Substitution Principle**

Implementations must respect the behavioral contracts of their interfaces.

**Interface Segregation Principle**

Interfaces should expose focused operations rather than unnecessary methods.

**Dependency Inversion Principle**

Business services should depend on abstractions rather than concrete database or cache clients.

## 4. Design Patterns

| Pattern | Application |
|---|---|
| Repository | PostgreSQL access abstraction |
| Strategy | ID generation algorithms |
| Factory | Infrastructure object construction |
| Adapter | Redis and database integrations |
| Observer | Event-driven analytics |
| Unit of Work | Transaction coordination |
| Dependency Injection | Service construction |
| Decorator | Logging and metrics |
| Circuit Breaker | Dependency failure protection |
| Singleton | Application-scoped resources where appropriate |

Patterns must solve actual design problems rather than introduce unnecessary complexity.

## 5. API Engineering

### API Versioning

Use `/api/v1/` for public API endpoints.

| Method | Endpoint | Responsibility |
|---|---|---|
| POST | `/api/v1/urls` | Create shortened URL |
| GET | `/api/v1/urls/{short_code}` | Retrieve URL information |
| PATCH | `/api/v1/urls/{short_code}` | Update URL |
| DELETE | `/api/v1/urls/{short_code}` | Delete URL |
| GET | `/api/v1/urls/{short_code}/stats` | Retrieve analytics |
| GET | `/healthz` | Liveness |
| GET | `/readyz` | Readiness |

### API Standards

- Pydantic request and response schemas.
- Consistent error structures.
- Correct HTTP status codes.
- Input validation.
- API version compatibility.
- Idempotency where applicable.
- Pagination for collection endpoints.
- OpenAPI documentation.

### Redirect Semantics

Use `302 Found` by default.

Use `301 Moved Permanently` only when permanent browser caching is intended.

## 6. Domain Modeling

### URL Entity

| Attribute | Type |
|---|---|
| id | BIGINT |
| short_code | VARCHAR(32) |
| long_url | TEXT |
| expires_at | TIMESTAMPTZ |
| is_active | BOOLEAN |
| created_at | TIMESTAMPTZ |
| updated_at | TIMESTAMPTZ |

### Domain Exceptions

- InvalidURLError
- InvalidAliasError
- AliasAlreadyExistsError
- LinkNotFoundError
- LinkExpiredError
- LinkDisabledError

Business exceptions must be translated into HTTP errors at the presentation boundary.

## 7. ID Generation and Base62

### Base62 Character Set

`0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ`

### Encoding

Convert coordinated integer identifiers into compact alphanumeric strings.

### ID Allocation Strategies

- PostgreSQL sequences.
- Redis atomic counters.
- Snowflake-style identifiers.

PostgreSQL sequences are the preferred initial implementation.

### Custom Alias Validation

```regex
^[a-zA-Z0-9_-]{3,32}$
```

Reserved routes must include:

- healthz
- readyz
- api
- docs
- redoc
- openapi.json
- admin
- metrics

Enforce alias uniqueness using database constraints.

Base62 is encoding, not encryption. Sequential identifiers are predictable.

## 8. Database Engineering

### PostgreSQL

PostgreSQL acts as the primary source of truth.

### Database Practices

- Relational modeling.
- Normalization.
- Primary and foreign keys.
- Unique constraints.
- B-Tree indexing.
- Query optimization.
- Transaction management.
- Isolation levels.
- Concurrent write handling.
- Database replication.
- Backup and recovery.

### SQLAlchemy

Use asynchronous SQLAlchemy with:

- AsyncEngine.
- AsyncSession.
- Centralized session management.
- Connection pooling.
- Transaction boundaries.

### Alembic

All schema changes must use versioned migrations.

Never modify production schemas manually.

## 9. Redis and Caching

### Cache-Aside

Use Redis before PostgreSQL for short-code resolution.

Recommended key:

`url:{short_code}`

### Caching Strategies

- Cache-Aside.
- Write-Through.
- Negative Caching.
- TTL Management.
- Cache Invalidation.
- Cache Stampede Prevention.
- Cache Penetration Prevention.

### Failure Handling

Redis failures should not automatically make the entire application unavailable.

Use PostgreSQL fallback where appropriate.

## 10. Distributed Systems

Understand:

- Horizontal scaling.
- Stateless services.
- Consistency models.
- Availability.
- Fault tolerance.
- Race conditions.
- Concurrency control.
- Distributed coordination.
- Idempotency.
- Event delivery guarantees.
- Database replication.
- Partitioning and sharding.

Introduce distributed infrastructure only when actual requirements justify it.

## 11. Security Engineering

### URL Validation

Allow:

- HTTP
- HTTPS

Reject:

- javascript:
- data:
- vbscript:
- file:
- Credential-embedded URLs.
- Malformed URLs.

### Security Practices

- SSRF protection for outbound URL fetching.
- SQL injection prevention.
- Rate limiting.
- Authentication and authorization.
- Secure secret management.
- Input validation.
- Abuse detection.
- Privacy-aware analytics.

The redirect service should not fetch destination URLs unnecessarily.

## 12. Event-Driven Architecture

Analytics should be processed outside the critical redirect path.

### Technologies

- Redis Streams.
- RabbitMQ.
- Kafka.

### Event Processing Concepts

- Event schemas.
- Producers and consumers.
- Retry policies.
- Duplicate event detection.
- Consumer acknowledgements.
- Dead-letter handling.
- Transactional outbox.

Redis Streams are a suitable initial option.

## 13. Asynchronous Programming

Use Python asyncio and asynchronous libraries.

Important concepts:

- Event loop.
- Coroutines.
- Async database operations.
- Async Redis operations.
- Concurrency.
- Task cancellation.
- Resource lifecycle.
- Background processing.
- Graceful shutdown.

Never perform blocking I/O inside asynchronous request handlers.

## 14. Testing Engineering

### Testing Tools

- Pytest.
- Pytest-Asyncio.
- HTTPX.
- Pytest-Cov.

### Testing Categories

- Unit testing.
- Integration testing.
- API testing.
- Contract testing.
- Database testing.
- Cache testing.
- Concurrency testing.
- Failure testing.
- Load testing.
- Stress testing.

### Coverage Targets

| Component | Target |
|---|---:|
| Base62 | 100% |
| Domain logic | 90% |
| Overall application | 80% |

Coverage must be supported by meaningful assertions.

## 15. Performance Engineering

Measure:

- Request latency.
- P50, P95, P99.
- Throughput.
- Cache hit ratio.
- Database query duration.
- Connection pool utilization.
- CPU usage.
- Memory usage.

Use realistic load tests before establishing production SLAs.

## 16. Reliability Engineering

Understand and apply:

- Timeouts.
- Exponential backoff.
- Retry policies.
- Circuit breakers.
- Bulkheads.
- Graceful degradation.
- Failure isolation.
- Health checks.
- Recovery strategies.
- Disaster recovery.

## 17. Observability

Use:

- Structured logging.
- Request correlation IDs.
- Application metrics.
- Distributed tracing.
- Error monitoring.
- Prometheus.
- Grafana.

Track redirect latency, cache performance, database health, and event processing failures.

## 18. DevOps and Deployment

### Docker

Use containerized application environments.

### Deployment Concepts

- Docker Compose.
- Production Docker images.
- Environment configuration.
- CI/CD.
- Database migration deployment.
- Rolling deployments.
- Rollbacks.
- Horizontal scaling.
- Monitoring.

## 19. Engineering Decision Principles

The system follows these engineering priorities:

1. Correctness before optimization.
2. Security before convenience.
3. Simplicity before unnecessary abstraction.
4. Database constraints for data integrity.
5. Dependency inversion for maintainability.
6. Measured performance improvements.
7. Reliable event processing.
8. Progressive scalability.

---

**Engineering Objective:** Build a modular, maintainable, secure, asynchronous, and production-ready URL Shortener using established software engineering principles.