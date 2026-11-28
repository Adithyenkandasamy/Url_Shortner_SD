# Production-Grade URL Shortener

A high-performance, asynchronous URL shortener backend built with **Python 3.10+**, **FastAPI**, **PostgreSQL**, **SQLAlchemy Async**, **Redis**, and **Alembic**, following **Clean Architecture** and **SOLID principles**.

---

## 1. Architecture & Design

### Clean Architecture Layers
```
url-shortener/
├── app/
│   ├── main.py                  # ASGI app factory, middleware & router inclusion
│   ├── api/                     # Presentation layer
│   │   ├── dependencies.py      # Dependency injection providers & rate limiter
│   │   ├── exception_handlers.py# Domain exception translation to HTTP responses
│   │   └── v1/
│   │       ├── routes/          # API endpoints (urls, redirects, health)
│   │       └── schemas/         # Pydantic v2 request/response schemas
│   ├── domain/                  # Enterprise business rules (pure Python, zero I/O)
│   │   ├── entities/            # ShortURL, ClickEvent
│   │   ├── interfaces/          # URLRepository, CacheRepository, IDGenerator, EventPublisher, AnalyticsRepository
│   │   ├── exceptions/          # Domain exceptions (LinkNotFoundError, AliasAlreadyExistsError, etc.)
│   │   └── value_objects/       # Base62 encoding/decoding, URLValidator, AliasValidator
│   ├── services/                # Application use-case coordination
│   │   ├── url_service.py       # Creation, updates, deletion, inspection
│   │   ├── redirect_service.py  # Cache-aside short-code resolution & 302 redirects
│   │   └── analytics_service.py # Aggregated click statistics reporting
│   ├── infrastructure/          # External frameworks and databases
│   │   ├── database/            # SQLAlchemy Async models, session factory, PostgreSQL repos
│   │   ├── cache/               # Redis async cache with resilient failure fallback
│   │   ├── id_generation/       # Sequence-based ID generation (PostgreSQL / SQLite fallback)
│   │   └── events/              # Redis Streams event publisher & background worker
│   └── core/                    # Cross-cutting concerns
│       ├── config.py            # Pydantic Settings
│       ├── logging.py           # Structured JSON logging & correlation IDs
│       └── lifespan.py          # FastAPI application startup & shutdown management
├── alembic/                     # Database migrations
├── tests/                       # Unit and integration test suite
├── Dockerfile                   # Multi-stage production container
├── docker-compose.yml           # Multi-container orchestration (App, Postgres, Redis)
└── pyproject.toml               # Project metadata and dependencies
```

---

## 2. Key Features

- **Base62 Encoding:** Pure, deterministic Base62 encoding (`0-9, a-z, A-Z`) backed by 100% test coverage.
- **Custom Aliases:** Support for user-defined short codes (`^[a-zA-Z0-9_-]{3,32}$`), blocking reserved routes (`admin`, `healthz`, `readyz`, `docs`, etc.) and preventing collisions via database constraints.
- **Cache-Aside Redis:** Low-latency URL resolution with configurable TTL, cache invalidation on updates/deletes, negative caching (`url:miss:{code}`) to protect against cache penetration, and graceful degradation during Redis outages.
- **Asynchronous Analytics:** Click events are emitted to Redis Streams outside the critical redirect path, parsed by a background worker using `user-agents` (detecting device category, browser, and OS), and persisted to PostgreSQL.
- **Security Engineering:** Scheme restriction to HTTP/HTTPS, control character rejection, credential-embedded URL rejection, URL length limits, and sliding-window rate limiting.
- **Observability:** Structured JSON logging with request correlation IDs (`X-Correlation-ID`) and separate liveness (`/healthz`) and readiness (`/readyz`) health endpoints.

---

## 3. Quickstart with Docker Compose

To start the complete system (FastAPI application, PostgreSQL 16, and Redis 7):

```bash
# Clone and navigate to repository
cd /path/to/Url_Shortner_SD

# Launch application stack
docker compose up -d --build
```

The services will become available at:
- **API Server & Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **Liveness Probe:** [http://localhost:8000/healthz](http://localhost:8000/healthz)
- **Readiness Probe:** [http://localhost:8000/readyz](http://localhost:8000/readyz)

---

## 4. Local Development Setup

### 1. Prerequisites
- Python 3.10+
- PostgreSQL
- Redis

### 2. Virtual Environment Setup
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

### 3. Database Migrations
Apply versioned schema migrations via Alembic:
```bash
alembic upgrade head
```

### 4. Run Development Server
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## 5. API Reference

### 5.1 Create Shortened URL
`POST /api/v1/urls`

```bash
curl -X POST http://localhost:8000/api/v1/urls \
  -H "Content-Type: application/json" \
  -d '{
    "long_url": "https://example.com/very/long/destination/url",
    "custom_alias": "launch2026",
    "expires_at": "2027-12-31T23:59:59Z"
  }'
```

**Response (`201 Created`):**
```json
{
  "success": true,
  "data": {
    "short_code": "launch2026",
    "short_url": "http://localhost:8000/launch2026",
    "long_url": "https://example.com/very/long/destination/url",
    "created_at": "2026-11-28T08:00:00Z",
    "updated_at": "2026-11-28T08:00:00Z",
    "expires_at": "2027-12-31T23:59:59Z",
    "is_active": true
  },
  "error": null
}
```

### 5.2 Redirect to Destination URL
`GET /{short_code}`

```bash
curl -i http://localhost:8000/launch2026
```

**Response (`302 Found`):**
```http
HTTP/1.1 302 Found
Location: https://example.com/very/long/destination/url
Cache-Control: private, max-age=90
X-Correlation-ID: 7f7f9175-1df7-4bc2-8f96-3c7d678ad9fa
```

### 5.3 Retrieve URL Metadata
`GET /api/v1/urls/{short_code}`

```bash
curl http://localhost:8000/api/v1/urls/launch2026
```

### 5.4 Update URL Destination or Expiry
`PATCH /api/v1/urls/{short_code}`

```bash
curl -X PATCH http://localhost:8000/api/v1/urls/launch2026 \
  -H "Content-Type: application/json" \
  -d '{
    "long_url": "https://example.com/new-destination",
    "is_active": true
  }'
```

### 5.5 Delete Shortened URL
`DELETE /api/v1/urls/{short_code}`

```bash
curl -X DELETE http://localhost:8000/api/v1/urls/launch2026
```

### 5.6 Click Analytics
`GET /api/v1/urls/{short_code}/stats`

```bash
curl http://localhost:8000/api/v1/urls/launch2026/stats
```

**Response (`200 OK`):**
```json
{
  "success": true,
  "data": {
    "short_code": "launch2026",
    "total_clicks": 1420,
    "first_click": "2026-11-28T08:15:30Z",
    "last_click": "2026-11-28T12:45:10Z",
    "referrers": [
      {"referrer": "https://google.com", "count": 820},
      {"referrer": "Direct / None", "count": 600}
    ],
    "devices": [
      {"device": "Desktop", "count": 910},
      {"device": "Mobile", "count": 510}
    ],
    "browsers": [
      {"browser": "Chrome", "count": 1100},
      {"browser": "Safari", "count": 320}
    ],
    "operating_systems": [
      {"os": "Windows", "count": 700},
      {"os": "iOS", "count": 400},
      {"os": "Linux", "count": 320}
    ]
  },
  "error": null
}
```

---

## 6. Automated Testing & Verification

The test suite covers unit tests, repository integration tests, API route tests, and concurrency race-condition tests:

```bash
# Run pytest with code coverage report
./.venv/bin/pytest tests/ --cov=app --cov-report=term-missing
```

### Test Coverage Highlights
- **Base62:** 100%
- **PostgresURLRepository:** 98%
- **PostgresAnalyticsRepository:** 100%
- **Redis Cache Repository:** 93%
- **Redirect Route & Service:** 82-100%
- **Overall Application:** >88%
