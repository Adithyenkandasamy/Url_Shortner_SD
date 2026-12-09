# URL Shortener — Scalable Distributed Backend

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Async-009688?style=flat-square&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7_(Cache_+_Streams)-DC382D?style=flat-square&logo=redis&logoColor=white)
![Kubernetes](https://img.shields.io/badge/Kubernetes-HPA_Ready-326CE5?style=flat-square&logo=kubernetes&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)
![Coverage](https://img.shields.io/badge/Coverage-98%25-2EA44F?style=flat-square)

A horizontally scalable, asynchronous URL shortener built with **FastAPI**, **PostgreSQL 16 (`asyncpg`)**, **SQLAlchemy Async**, and **Redis 7**, following **Clean Architecture** and **SOLID** principles. Includes a monochrome **Web UI (`/ui`)**, **Nginx load balancing**, **Kubernetes + HPA autoscaling manifests**, and **async load-testing benchmarks**.

> This repository is a learning and portfolio project focused on production-readiness, containerization, Azure deployment, and performance measurement. The 10,000-read/second and 1,000-write/second goals are targets—not claimed results. See the measured results below.

## What This Project Demonstrates

- Stateless asynchronous API design with FastAPI and SQLAlchemy Async.
- PostgreSQL persistence with Alembic migrations and PgBouncer-compatible connection URLs.
- Redis cache-aside redirects, negative caching, rate limiting, and Redis Streams analytics events.
- Separate API and analytics-worker deployments so redirect traffic is not blocked by analytics writes.
- Dockerized local development and Kubernetes deployment manifests for AKS.
- HPA-based API scaling, readiness/liveness probes, graceful termination settings, and a PodDisruptionBudget.
- GitHub Actions CI/CD for tests, image builds, ACR publishing, and optional manual AKS deployment.

## Public-Safe Deployment Screenshot

The screenshot below has Azure account email, subscription information, resource identifiers, registry details, and API server addresses redacted:

![Redacted Azure AKS overview](docs/screenshots/azure-aks-overview-redacted.png)

---

## 📸 Screenshots

| Web UI — Shorten Link (Light) | Web UI — Live Analytics (Dark) |
| :---: | :---: |
| ![Web UI Shorten Link](docs/screenshots/ui-shorten-light.png) | ![Web UI Analytics](docs/screenshots/ui-analytics-dark.png) |

**Backend API Documentation (Swagger UI — `/docs`)**

![Swagger API Docs](docs/screenshots/api-swagger.png)

---

## 🏗️ Architecture Overview

```text
Client ──► Load Balancer (Nginx :8080 / K8s LoadBalancer :80)
             ├──► FastAPI Replica 1 ──┐
             ├──► FastAPI Replica 2 ──┼──► Redis (:6379)
             └──► FastAPI Replica N ──┘      ├── Cache-Aside & Negative Cache
                        │                    ├── Sliding-Window Rate Limiter (ZSET)
                        ▼                    └── Stream (url_shortener:click_events)
                  PostgreSQL (:5432)                   │
                  (urls, analytics) ◄── AnalyticsWorker┘
```

### Project Structure

```text
Url_Shortner_SD/
├── app/
│   ├── main.py                      # FastAPI app factory, correlation-ID & latency middleware
│   ├── static/index.html            # Minimal monochrome Web UI (/ui)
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
├── docker/                          # Per-service Compose definitions
│   ├── app.yml                      # FastAPI service (:8000)
│   ├── postgres.yml                 # Production PostgreSQL (:5432)
│   ├── postgres-test.yml            # Isolated Test PostgreSQL (:5433, profile: test)
│   └── redis.yml                    # Redis (:6379, AOF enabled)
├── k8s/                             # Kubernetes manifests (AKS / K8s ready)
│   ├── api-deployment.yaml          # FastAPI Deployment with probes and resource settings
│   ├── worker-deployment.yaml       # Separate analytics worker Deployment
│   ├── api-hpa.yaml                 # HPA (2 -> 10 API pods at 70% CPU)
│   ├── migration-job.yaml           # One-shot database migration Job
│   ├── service.yaml                 # Public LoadBalancer Service
│   ├── namespace.yaml                # Application namespace
│   └── pdb.yaml                      # Pod Disruption Budget
├── scripts/
│   └── load_test.py                 # Async read/write throughput & latency benchmark
├── tests/                           # Unit, integration, repository & concurrency tests
├── docker-compose.yml               # Root orchestrator (includes ./docker/*.yml)
├── Dockerfile                       # Multi-stage non-root production image
└── pyproject.toml                   # Project metadata, dependencies & pytest/coverage config
```

---

## ✨ Key Features

- **Horizontally Scalable & Stateless:** Zero in-memory session state—scale replicas behind Nginx (`least_conn`, `keepalive`) or Kubernetes `HorizontalPodAutoscaler`.
- **Random Base62 Short Codes & Custom Aliases:** Generates collision-checked 7-character Base62 codes (`0-9a-zA-Z`, $62^7 \approx 3.52\text{T}$ combinations) or validates custom aliases (`^[a-zA-Z0-9_-]{3,32}$`), blocking reserved routes.
- **Cache-Aside + Negative Caching:** Serves redirects from Redis RAM (`url:{code}`, up to 24h TTL), caches missing lookups (`url:miss:{code}`, 60s TTL) to block 404 floods, invalidates immediately on update/delete, and degrades gracefully to PostgreSQL during Redis outages.
- **HTTP `302 Found` Redirects:** Preserves server-side analytics tracking and instant link updates/expirations (with `Cache-Control: private, max-age=90`).
- **Non-Blocking Async Analytics (Redis Streams):** Redirects emit click events (`XADD`) without waiting for DB writes; `AnalyticsWorker` consumes batches (`XREADGROUP` / `XACK`), parses device/browser/OS via `user-agents`, and persists to PostgreSQL.
- **Security & Rate Limiting:** Restricts schemes to HTTP/HTTPS, rejects embedded credentials and control characters, and applies a fail-open Redis `ZSET` sliding-window rate limiter (`100` req / `60s` per IP on `/api/v1/urls`).
- **Observability & UI:** Structured JSON logging with `X-Correlation-ID` propagation, `/healthz` & `/readyz` probes, Swagger UI (`/docs`), and a clean monochrome Web UI (`/ui`).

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

### Per-Container Logs
```bash
docker logs -f url_shortener_app
docker logs -f url_shortener_postgres
docker logs -f url_shortener_postgres_test
docker logs -f url_shortener_redis
```

### Endpoints
- **Web UI:** `http://localhost:8000/ui`
- **API Docs (Swagger):** `http://localhost:8000/docs`
- **Liveness Probe:** `http://localhost:8000/healthz`
- **Readiness Probe:** `http://localhost:8000/readyz`

---

## ⚖️ Local Multi-Instance Scaling (Nginx + 3 Replicas)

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

## ☸️ Kubernetes Deployment & HPA Autoscaling (AKS)

The `k8s/` manifests deploy the API and analytics worker. PostgreSQL and Redis are external managed services in the Azure deployment; they are not Kubernetes replicas. The API starts with two pods and the HPA can scale it from **2 to 10 pods** at a **70% average CPU target**. HPA scale-out is reactive, so one-second bursts should use pre-warmed pods rather than relying on HPA to create capacity during the burst.

1. **Connect to AKS and create the namespace:**
   ```bash
   az aks get-credentials --resource-group <RESOURCE_GROUP> --name <AKS_NAME> --overwrite-existing
   kubectl apply -f k8s/namespace.yaml
   ```
2. **Create production configuration:**
   Store `DATABASE_URL` and `REDIS_URL` in a Kubernetes Secret and `BASE_URL` in a ConfigMap. Do not commit `.env` files, passwords, Redis keys, service-principal JSON, subscription IDs, or private endpoints.
3. **Build and publish the image:**
   GitHub Actions builds the image and pushes immutable SHA and `latest` tags to ACR. Azure for Students environments may not allow ACR Tasks, so the workflow builds with Docker Buildx and pushes through the authenticated ACR registry.
4. **Deploy the application:**
   ```bash
   kubectl apply -f k8s/migration-job.yaml -n url-shortener
   kubectl apply -f k8s/api-deployment.yaml -f k8s/worker-deployment.yaml \
     -f k8s/service.yaml -f k8s/api-hpa.yaml -f k8s/pdb.yaml -n url-shortener
   ```
5. **Verify pods and public IP:**
   ```bash
   kubectl get pods -n url-shortener
   kubectl get hpa -n url-shortener
   kubectl get service url-shortener-service -n url-shortener
   ```
   Open `http://<EXTERNAL-IP>/ui` in your browser.
6. **Live HPA load test:**
   ```bash
   # Watch HPA scale pods from 2 -> 10
   kubectl get hpa -n url-shortener -w

   # Generate in-cluster read load (create a short link first via /ui or curl)
   kubectl run -it --rm load-generator --image=busybox --restart=Never -- /bin/sh -c \
     "for i in \$(seq 1 20); do (while true; do wget -q -O- http://url-shortener-service/<short_code> > /dev/null; done) & done; wait"
   ```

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

- **Test Suite:** **106 passed**, 0 failed (unit, API integration, PostgreSQL repository & concurrency tests)
- **Total Coverage:** **98%** (13 of the remaining missed lines are `@abstractmethod` `pass` stubs in `app/domain/interfaces/`)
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

### AKS Measurements

The following measurements were collected against a temporary AKS deployment using an async HTTP client with concurrency 200. They are useful baseline results, not proof of the final capacity target:

| Workload | Requests | Total time | Throughput | p50 | p95 | p99 | Statuses |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| Reads | 10,000 | 33.62s | 297.4 req/s | 436.66ms | 2,039.59ms | 3,142.74ms | 302: 10,000 |
| Writes | 1,000 | 4.91s | 203.6 req/s | 630.35ms | 2,610.32ms | 3,928.08ms | 201: 1,000 |

The default isolated benchmark sends the reads first and writes afterward. It also reads the same seeded short code repeatedly, which measures a hot-cache Redis path. It does not represent 10,000 distinct cold reads and 1,000 simultaneous writes. The script must be extended or run in multiple load-generator processes for an exact mixed-traffic target test.

The target remains:

```text
10,000 reads/second + 1,000 writes/second = 11,000 requests/second
```

To validate that target responsibly, pre-warm the API replicas, use enough node capacity, generate traffic from multiple independent load generators, and record API latency, PostgreSQL connections/CPU, Redis hit rate, pod count, node count, and error rate. More pods improve parallelism, but they do not remove PostgreSQL write limits or make HPA scale instantaneously.

## 🔐 CI/CD and Secret Safety

The workflow in `.github/workflows/ci-cd.yml` runs tests on pushes and pull requests. Deployment is intentionally manual through **GitHub Actions → CI/CD → Run workflow**, so a normal push does not attempt to modify a stopped AKS cluster.

Required GitHub configuration:

- Repository secret `AZURE_CREDENTIALS`: service-principal JSON.
- Repository secret `DATABASE_URL`: PostgreSQL/PgBouncer connection URL with an encoded password.
- Repository secret `REDIS_URL`: TLS Redis connection URL with an encoded access key.
- Repository variable `BASE_URL`: the public application URL, without `/ui` or a trailing slash.

Never publish credential JSON, passwords, Redis keys, subscription IDs, private API server addresses, or `.env` files. Use `.env.example` as the shareable configuration template.

---

## 🚀 Production Scaling Roadmap (10k+ req/s)

Because the application tier is stateless, scaling from single-machine benchmarks to multi-node production requires infrastructure upgrades rather than rewriting business logic:
- **Multi-Node Compute:** Deploy 10–20+ app replicas across dedicated VMs/Kubernetes nodes behind an L4/L7 Load Balancer.
- **Redis Cluster:** Shard cache keys across nodes with `allkeys-lru` eviction and `MAXLEN ~` stream trimming.
- **PostgreSQL Scaling:** Add **PgBouncer** connection pooling, read replicas for analytics queries, monthly partitioning on `analytics`, and sharding/Snowflake IDs at extreme write volume.
- **Dedicated Workers & Monitoring:** Run `AnalyticsWorker` in separate scaled containers and export Prometheus/Grafana metrics (`p95`/`p99`, 5xx rate, stream lag).

---

> *"There are only two hard things in Computer Science: cache invalidation, naming things, and returning `302` instead of `301` so your analytics don't vanish."* 😄
