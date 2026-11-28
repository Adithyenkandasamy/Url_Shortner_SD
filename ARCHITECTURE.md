# URL Shortener — System Architecture

# 1. System Overview

The URL Shortener converts long URLs into compact identifiers and resolves them through HTTP redirects.

The system uses PostgreSQL for persistent storage and Redis for low-latency retrieval.

The architecture separates URL management, redirect resolution, persistence, caching, and analytics.

## 2. Technology Stack

| Component | Technology |
|---|---|
| Language | Python |
| Backend | FastAPI |
| Validation | Pydantic |
| Database | PostgreSQL |
| ORM | SQLAlchemy Async |
| Migrations | Alembic |
| Cache | Redis |
| Identifier | Base62 |
| Testing | Pytest |
| API Testing | HTTPX |
| Containerization | Docker |

## 3. High-Level Design

### Component Architecture

```mermaid
flowchart TD
    Client --> API
    API --> URLService
    API --> RedirectService

    URLService --> Validator
    URLService --> IDGenerator
    URLService --> URLRepository

    RedirectService --> CacheRepository
    RedirectService --> URLRepository

    URLRepository --> PostgreSQL
    CacheRepository --> Redis

    RedirectService --> EventPublisher
    EventPublisher --> EventQueue
    EventQueue --> AnalyticsWorker
    AnalyticsWorker --> AnalyticsRepository
    AnalyticsRepository --> PostgreSQL
```

### Component Responsibilities

| Component | Responsibility |
|---|---|
| FastAPI | HTTP interface |
| URLService | URL creation and management |
| RedirectService | Short-code resolution |
| URLValidator | URL safety validation |
| IDGenerator | Unique identifier allocation |
| Base62Encoder | Identifier encoding |
| URLRepository | Persistent storage |
| CacheRepository | Redis operations |
| EventPublisher | Click event publishing |
| AnalyticsWorker | Analytics processing |

## 4. URL Creation — Write Path

Endpoint:

`POST /api/v1/urls`

Request:

```json
{
  "long_url": "https://example.com/products",
  "custom_alias": null,
  "expires_at": null
}
```

Sequence:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant S as URLService
    participant V as Validator
    participant I as IDGenerator
    participant R as Repository
    participant D as PostgreSQL
    participant Cache as Redis

    C->>A: POST /api/v1/urls
    A->>S: create_url(request)
    S->>V: validate(long_url)
    V-->>S: Valid

    S->>I: generate_id()
    I-->>S: Integer ID

    S->>S: Encode Base62
    S->>R: save(url)
    R->>D: INSERT
    D-->>R: Saved URL
    R-->>S: URL Entity

    S->>Cache: SET url:{short_code}
    S-->>A: ShortURL
    A-->>C: 201 Created
```

### Processing Responsibilities

1. Validate request.
2. Validate destination URL.
3. Validate custom alias if provided.
4. Generate unique identifier when using automatic allocation.
5. Encode identifier using Base62.
6. Persist URL in PostgreSQL.
7. Populate Redis.
8. Return shortened URL and metadata.

Database uniqueness constraints remain the final authority for collision prevention.

## 5. URL Redirection — Read Path

Endpoint:

`GET /{short_code}`

Sequence:

```mermaid
sequenceDiagram
    participant C as Client
    participant API as FastAPI
    participant S as RedirectService
    participant Redis
    participant DB as PostgreSQL
    participant E as EventPublisher

    C->>API: GET /abc123
    API->>S: resolve("abc123")
    S->>Redis: GET url:abc123

    alt Cache Hit
        Redis-->>S: URL metadata
    else Cache Miss
        Redis-->>S: Missing
        S->>DB: SELECT URL
        DB-->>S: URL metadata
        S->>Redis: Populate cache
    end

    S->>S: Validate active status and expiry
    S-->>API: Destination URL
    API-->>C: 302 Redirect

    S->>E: Publish click event
```

The redirect response must not wait for expensive analytics processing.

## 6. Low-Level Design

### Domain Entities

#### ShortURL

```python
@dataclass
class ShortURL:
    id: int
    short_code: str
    long_url: str
    created_at: datetime
    expires_at: datetime | None
    is_active: bool
```

#### ClickEvent

```python
@dataclass
class ClickEvent:
    event_id: str
    short_code: str
    clicked_at: datetime
    user_agent: str | None
    referer: str | None
```

### Core Interfaces

```python
class URLRepository(ABC):
    @abstractmethod
    async def save(self, url: ShortURL) -> ShortURL:
        pass

    @abstractmethod
    async def get_by_code(
        self,
        short_code: str
    ) -> ShortURL | None:
        pass

    @abstractmethod
    async def delete(
        self,
        short_code: str
    ) -> bool:
        pass
```

```python
class CacheRepository(ABC):
    @abstractmethod
    async def get(self, key: str):
        pass

    @abstractmethod
    async def set(self, key: str, value, ttl: int):
        pass

    @abstractmethod
    async def delete(self, key: str):
        pass
```

Additional interfaces:

- IDGenerator
- EventPublisher
- AnalyticsRepository

### Service Responsibilities

| Service | Responsibility |
|---|---|
| URLService | Creation and modification |
| RedirectService | URL resolution |
| AnalyticsService | Click analytics |
| URLValidator | URL validation |
| Base62Encoder | Identifier conversion |

## 7. Database Design

### URLs Table

| Column | Type | Constraints |
|---|---|---|
| id | BIGINT | Primary key |
| short_code | VARCHAR(32) | Unique, not null |
| long_url | TEXT | Not null |
| expires_at | TIMESTAMPTZ | Nullable |
| is_active | BOOLEAN | Not null |
| created_at | TIMESTAMPTZ | Not null |
| updated_at | TIMESTAMPTZ | Not null |

### Analytics Table

| Column | Type | Constraints |
|---|---|---|
| id | BIGINT | Primary key |
| event_id | UUID | Unique |
| short_code | VARCHAR(32) | Not null |
| clicked_at | TIMESTAMPTZ | Not null |
| user_agent | TEXT | Nullable |
| referer | TEXT | Nullable |

### Indexes

- Unique B-Tree index on `short_code`.
- Index on `expires_at` where cleanup queries justify it.
- Index on analytics `short_code`.
- Index on analytics `clicked_at`.

Indexes must be evaluated against actual query patterns.

## 8. Redis Design

### Cache Keys

```text
url:{short_code}
url:miss:{short_code}
```

### Cached Data

```json
{
  "short_code": "abc123",
  "long_url": "https://example.com",
  "expires_at": null,
  "is_active": true
}
```

### Cache Policy

- Active URL: configurable TTL.
- Negative lookup: short TTL.
- Cache invalidation after updates and deletions.
- PostgreSQL fallback during cache failures.

Expiration must be checked against authoritative data or a trustworthy cached expiration value.

## 9. ID Generation Design

Recommended initial implementation:

```text
PostgreSQL Sequence
        |
        v
    BIGINT ID
        |
        v
   Base62 Encoder
        |
        v
    Short Code
```

Alternative strategies:

- Redis INCR.
- Snowflake-style distributed identifiers.

The ID generator must be abstracted behind an interface.

## 10. Error Handling

| Condition | HTTP Status |
|---|---|
| Invalid request | 422 |
| Invalid URL | 422 |
| Missing short code | 404 |
| Expired URL | 404 |
| Duplicate alias | 409 |
| Rate limit exceeded | 429 |
| Unexpected internal failure | 500 |

Use structured error responses.

Never expose internal stack traces.

## 11. Failure Handling

| Failure | Mitigation |
|---|---|
| Redis unavailable | PostgreSQL fallback |
| Database unavailable | Fail readiness check |
| Duplicate alias | Database uniqueness constraint |
| Cache stampede | Request coalescing |
| Invalid code scans | Negative caching and rate limiting |
| Event publishing failure | Durable queue or outbox when required |
| Expired links | Expiration validation |

## 12. Security Architecture

- HTTP/HTTPS-only destination URLs.
- Malformed URL rejection.
- Credential-embedded URL rejection.
- SSRF protection for any outbound fetching.
- Rate limiting.
- Secure secret management.
- Authentication and authorization when user accounts are introduced.
- Privacy-aware analytics.

## 13. Deployment Architecture

```mermaid
flowchart TD
    Internet --> ReverseProxy
    ReverseProxy --> API1
    ReverseProxy --> API2

    API1 --> PostgreSQL
    API2 --> PostgreSQL

    API1 --> Redis
    API2 --> Redis

    API1 --> EventQueue
    API2 --> EventQueue

    EventQueue --> Worker
    Worker --> PostgreSQL
```

Application instances should remain stateless.

## 14. Scalability Roadmap

### Stage 1 — Initial Production Architecture

- FastAPI.
- PostgreSQL.
- Redis.
- Docker.
- Async SQLAlchemy.

### Stage 2 — Growing Traffic

- Database query optimization.
- Connection pool tuning.
- Distributed rate limiting.
- Background workers.
- Monitoring.

### Stage 3 — Higher Traffic

- Read replicas.
- Dedicated analytics infrastructure.
- Advanced caching.
- Event streaming.

### Stage 4 — Large Scale

- Distributed ID generation.
- Database partitioning.
- Sharding.
- Multi-region architecture.

Each stage should be introduced according to measurable system requirements.

---

**Architecture Objective:** Maintain a modular architecture with clear domain boundaries, predictable data flows, reliable persistence, efficient caching, and a progressive path toward horizontal scalability.