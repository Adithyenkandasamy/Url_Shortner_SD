# 🔗 Scalable URL Shortener — Async Distributed Backend

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Async-009688?style=flat-square&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7_(Cache_+_Streams)-DC382D?style=flat-square&logo=redis&logoColor=white)
![Nginx](https://img.shields.io/badge/Nginx-Load_Balancer-009639?style=flat-square&logo=nginx&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-105_Passed-2EA44F?style=flat-square)
![Coverage](https://img.shields.io/badge/Coverage-98%25-2EA44F?style=flat-square)

A **horizontally scalable, asynchronous URL shortener** engineered with **Clean Architecture** and **SOLID principles**. Designed for high-read workloads with **Nginx load balancing**, **stateless FastAPI replicas**, **Redis cache-aside & negative caching**, **Redis Streams** for non-blocking click analytics, and **PostgreSQL (`asyncpg`)** for durable storage.

---

## 🏗️ Architecture Overview

```text
Client ──► 🌐 Nginx Load Balancer (:8080, least_conn, keepalive)
             ├──► ⚡ FastAPI Replica (:8001) ──┐
             ├──► ⚡ FastAPI Replica (:8002) ──┼──► 🔴 Redis (:6379)
             └──► ⚡ FastAPI Replica (:8003) ──┘      ├── Cache-Aside & Negative Cache
                        │                             ├── Sliding-Window Rate Limiter (ZSET)
                        ▼                             └── Event Stream (url_shortener:click_events)
                  🐘 PostgreSQL (:5432)                        │
                  (urls, analytics) ◄── ⚙️ AnalyticsWorker ────┘
```

### 📂 Project Structure

```text
Url_Shortner_SD/
├── app/
│   ├── main.py                      # FastAPI app factory, correlation-ID & latency middleware
│   ├── api/
│   │   ├── dependencies.py          # DI providers & Redis sliding-window rate limiter
│   │   ├── exception_handlers.py    # Centralized domain-to-HTTP error translation
│   │   └── v1/
│   │       ├── routes/              # /api/v1/urls, /{short_code}, /healthz, /readyz
│   │       └── schemas/             # Pydantic v2 request/response contracts
│   ├── domain/                      # Pure business logic (zero external I/O)
│   │   ├── entities/                # ShortURL, ClickEvent
│   │   ├── interfaces/              # Repository, Cache, IDGenerator, EventPublisher ABCs
│   │   ├── exceptions/              # LinkNotFoundError, AliasAlreadyExistsError, etc.
│   │   └── value_objects/           # Base62 (encode/decode/random), URLValidator, AliasValidator
│   ├── services/                    # URLService, RedirectService, AnalyticsService
│   ├── infrastructure/              # PostgreSQL repos, Redis cache & stream worker, SequenceIDGen
│   └── core/                        # Settings, structured JSON logging, lifespan management
├── alembic/                         # Versioned async database migrations
├── docker/                          # Modular per-service Compose definitions
│   ├── app.yml                      # FastAPI service (:8000)
│   ├── postgres.yml                 # Production PostgreSQL (:5432)
│   ├── postgres-test.yml            # Isolated Test PostgreSQL (:5433, profile: test)
│   └── redis.yml                    # Redis (:6379, AOF enabled)
├── scripts/
│   └── load_test.py                 # Async read/write throughput & latency benchmark
├── tests/                           # Unit, integration, repository & concurrency tests
├── docker-compose.yml               # Root orchestrator (includes ./docker/*.yml)
├── Dockerfile                       # Multi-stage non-root production image
└── pyproject.toml                   # Project metadata, dependencies & pytest/coverage config
```

---

## ✨ Key Engineering Features

- 🔀 **Horizontally Scalable & Stateless:** Zero in-memory session state—add as many FastAPI replicas as needed behind Nginx (`least_conn`, `keepalive 32`, passive health checks).
- 🎲 **Random Base62 Short Codes & Custom Aliases:** Generates collision-checked 7-character Base62 codes (`0-9a-zA-Z`, $62^7 \approx 3.52\text{T}$ combinations) or validates custom aliases (`^[a-zA-Z0-9_-]{3,32}$`), blocking reserved routes.
- ⚡ **Cache-Aside + Negative Caching:** Serves redirects from Redis RAM (`url:{code}`, up to 24h TTL), caches missing lookups (`url:miss:{code}`, 60s TTL) to block 404 floods, invalidates immediately on update/delete, and degrades gracefully to PostgreSQL during Redis outages.
- 🔁 **HTTP `302 Found` Redirects:** Preserves server-side analytics tracking and instant link updates/expirations (paired with `Cache-Control: private, max-age=90`).
- 📈 **Non-Blocking Async Analytics (Redis Streams):** Redirects emit click events (`XADD`) without waiting for DB writes; `AnalyticsWorker` consumes batches (`XREADGROUP` / `XACK`), parses device/browser/OS via `user-agents`, and persists to PostgreSQL.
- 🛡️ **Security & Rate Limiting:** Restricts schemes to HTTP/HTTPS, blocks embedded credentials and control characters, and enforces a fail-open Redis `ZSET` sliding-window rate limiter (`100` req / `60s` per IP on `/api/v1/urls`).
- 🔍 **Observability:** Structured JSON logging with `X-Correlation-ID` propagation plus `/healthz` (liveness) and `/readyz` (dependency readiness).

---

## 🐳 Quickstart (Docker Compose)

Run all `docker-compose` commands from the project root (`Url_Shortner_SD`).

```bash
# Start full production stack (App + Prod Postgres + Redis)
docker-compose up -d --build

# Start only Postgres and Redis (when running local Uvicorn replicas)
docker-compose up -d postgres redis

# Start isolated Test Postgres (port 5433, ephemeral tmpfs)
docker-compose --profile test up -d postgres_test

# Stop and remove all containers + network
docker-compose --profile test down
```

### 📋 Per-Container Logs
```bash
docker logs -f url_shortener_app
docker logs -f url_shortener_postgres
docker logs -f url_shortener_postgres_test
docker logs -f url_shortener_redis
```

### 🌐 Service Endpoints
- **Swagger UI:** `http://localhost:8000/docs`
- **Liveness Probe:** `http://localhost:8000/healthz`
- **Readiness Probe:** `http://localhost:8000/readyz`

---

## ⚖️ Multi-Instance Scaling (Nginx + 3 Replicas)

1. **Start Postgres and Redis:**
   ```bash
   docker-compose up -d postgres redis
   .venv/bin/alembic upgrade head
   ```
2. **Start 3 stateless Uvicorn servers:**
   ```bash
   uv run uvicorn app.main:app --host 127.0.0.1 --port 8001
   uv run uvicorn app.main:app --host 127.0.0.1 --port 8002
   uv run uvicorn app.main:app --host 127.0.0.1 --port 8003
   ```
3. **Configure Nginx (`listen 8080`):** Point `upstream` (`least_conn`, `keepalive 32`, `max_fails=3 fail_timeout=10s`) to `127.0.0.1:8001–8003`.

---

## 📡 API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/urls` | Create short URL (auto 7-char Base62 or `custom_alias`) |
| `GET` | `/{short_code}` | `302` redirect to destination & queue click analytics |
| `GET` | `/api/v1/urls/{short_code}` | Retrieve URL metadata |
| `PATCH` | `/api/v1/urls/{short_code}` | Update destination, expiry, or `is_active` |
| `DELETE` | `/api/v1/urls/{short_code}` | Delete URL & invalidate Redis cache |
| `GET` | `/api/v1/urls/{short_code}/stats` | Aggregated clicks, referrers, devices, browsers, OS |

<details>
<summary>Example cURL requests</summary>

```bash
# Create a short URL
curl -X POST http://localhost:8000/api/v1/urls \
  -H "Content-Type: application/json" \
  -d '{"long_url": "https://example.com/very/long/url", "custom_alias": "launch2026"}'

# Resolve & redirect
curl -i http://localhost:8000/launch2026

# Fetch analytics
curl http://localhost:8000/api/v1/urls/launch2026/stats
```

</details>

---

## 🧪 Testing & Code Coverage

```bash
# Run against isolated PostgreSQL 16 test container (recommended)
docker-compose --profile test up -d postgres_test
TEST_DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5433/url_shortener_test .venv/bin/pytest --cov=app --cov-report=term-missing

# Or run with default in-memory SQLite
.venv/bin/pytest --cov=app --cov-report=term-missing
```

- **Test Suite:** **105 passed**, 0 failed (unit, API integration, PostgreSQL repository & concurrency tests)
- **Total Coverage:** **98%** (`1050` statements; 13 of 24 missed lines are `@abstractmethod` `pass` stubs in `app/domain/interfaces/`)
- **100% Coverage:** `url_service.py`, `redirect_service.py`, `analytics_service.py`, `base62.py`, `url_validator.py`, `analytics_worker.py`, `redis_event_publisher.py`, `redis_cache_repository.py`, `postgres_analytics_repository.py`, `dependencies.py`, `exception_handlers.py`, `main.py`

---

## 📊 Performance Benchmarks

Measured locally on a 4-core laptop (Nginx `:8080` → 3 Uvicorn replicas, `RATE_LIMIT_ENABLED=false` for 1,000 single-IP writes):

```bash
# ApacheBench (10,000 reads, concurrency 200)
ab -n 10000 -c 200 http://localhost:8080/<short_code>

# ApacheBench (1,000 writes, concurrency 200)
ab -n 1000 -c 200 -p /tmp/url_payload.json -T application/json http://localhost:8080/api/v1/urls

# Python async load test
uv run python scripts/load_test.py --base-url http://localhost:8080 --reads 10000 --writes 1000 --concurrency 200
```

| Workload | Tool | Requests | Failed | Throughput | p50 | p95 | p99 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Reads (`GET /{code}`) | `ab -c 200` | 10,000 | **0** | **600.16 req/s** | 328ms | 356ms | 403ms |
| Writes (`POST /urls`) | `ab -c 200` | 1,000 | **0** | **250.85 req/s** | 744ms | 929ms | 1143ms |
| Reads (`GET /{code}`) | `load_test.py` | 10,000 | **0** | 140.2 req/s | 893ms | 4497ms | 7333ms |
| Writes (`POST /urls`) | `load_test.py` | 1,000 | **0** | 133.3 req/s | 925ms | 4097ms | 5652ms |

---

## 🚀 Production Scaling Roadmap (10k+ req/s)

Because the application tier is stateless, scaling from single-machine benchmarks to multi-node production requires infrastructure upgrades rather than rewriting business logic:
- **Multi-Node Compute:** Deploy 10–20+ app replicas across dedicated VMs/Kubernetes behind an L4/L7 Load Balancer.
- **Redis Cluster:** Shard cache keys across nodes with `allkeys-lru` eviction and `MAXLEN ~` stream trimming.
- **PostgreSQL Scaling:** Add **PgBouncer** connection pooling, read replicas for analytics queries, monthly partitioning on `analytics`, and sharding/Snowflake IDs at extreme write volume.
- **Dedicated Workers & Monitoring:** Run `AnalyticsWorker` in separate scaled containers and export Prometheus/Grafana metrics (`p95`/`p99`, 5xx rate, stream lag).
