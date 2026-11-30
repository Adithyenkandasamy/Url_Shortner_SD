> Run all `docker-compose` commands from the project root (`Url_Shortner_SD`), where `docker-compose.yml` lives. (`docker logs` works from any directory.)

### Start / Rebuild Services
- **All Production Services (App + Prod DB + Redis)**:
```bash
docker-compose up -d --build
```
- **App**:
```bash
docker-compose up -d --build app
```
- **Prod DB**:
```bash
docker-compose up -d postgres
```
- **Test DB**:
```bash
docker-compose --profile test up -d postgres_test
```
- **Redis**:
```bash
docker-compose up -d redis
```

### Stop Services
- **Stop a single service** (keeps container):
```bash
docker-compose stop app
```
- **Stop and remove all containers + network (including Test DB)**:
```bash
docker-compose --profile test down
```

### View Logs (per container)
```bash
docker logs -f url_shortener_app
docker logs -f url_shortener_postgres
docker logs -f url_shortener_postgres_test
docker logs -f url_shortener_redis
```

### Run Tests & Coverage (against Test DB)
```bash
TEST_DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5433/url_shortener_test .venv/bin/pytest --cov=app --cov-report=term-missing
```


### Run Tests & Coverage (against Test DB)
```bash
TEST_DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5433/url_shortener_test .venv/bin/pytest --cov=app --cov-report=term-missing
```