# webhk-dispatch

Pushes JSON webhooks out to user defined URLs, all async with retry + backoff. You POST payloads, it queues + sends them, logs the req IDs everywhere, and workers handle delivery till success or death.

**Stack:** FastAPI api, asyncpg/Postgres storage, Redis ARQ tasks+rate, ARQ jobs, httpx client, structlog logs.

## quickstart (docker)

```bash
bash ./start.sh
```

thats it. builds images, starts postgres + redis + api + worker, waits for
the api to be healthy, prints a test curl. stop w/ `docker compose down`
(add `-v` to wipe the db volume).

## quickstart (local, no docker)

```bash
uv sync
uv run python main.py                   # api
uv run arq app.worker.WorkerSettings    # worker
```

needs postgres + redis running locally (see `config.yaml` for defaults).

API basics:  
- `POST /destinations` — add target URL, returns `{id, url}`  
- `POST /webhooks/ingest` — take payload + dest, queued, `{reqId, attemptId}` back, 10rps max.

How it delivers:  
- Worker grabs job  
- POSTs via httpx, 10s timeout  
- On 2xx: success  
- Else: retry w/ delay = `2^retries * 5s`, up to 5 tries  
- On failout: lands in dead letter table

## config

Edit `config.yaml` or override w/ env vars (prefix `WHK_`). Env always wins.

```yaml
server:
  host: "0.0.0.0"
  port: 8000
  workers: 1
postgres:
  host: "localhost"
  port: 5432
  user: "postgres"
  password: "postgres"
  db: "webhk"
redis:
  url: "redis://localhost:6379/0"
delivery:
  rateLimit: 10
  maxRetries: 5
  baseDelaySec: 5
  httpTimeoutSec: 10.0
```

point to a different yaml w/ `WHK_CONFIG=/path/to/mine.yaml`.

tests (in-memory, no setup):
```bash
uv run pytest
```

## no circuit breaker (yet)

if a dest is hard-down every delivery still burns through all retries before
dead-lettering. would fix w/ a per-dest failure counter in redis, trip a
breaker flag w/ TTL, fast-fail while open, probe on expiry to half-open.