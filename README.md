# webhk-dispatch

Pushes JSON webhooks out to user defined URLs, all async with retry + backoff. You POST payloads, it queues + sends them, logs the req IDs everywhere, and workers handle delivery till success or death.

**Stack:** FastAPI api, asyncpg/Postgres storage, Redis ARQ tasks+rate, ARQ jobs, httpx client, structlog logs.

Spin up fast:  
```bash
uv sync
uv run python main.py                   # api  
uv run arq app.worker.WorkerSettings    # worker
```

API basics:  
- `POST /destinations` — add target URL, returns `{id, url}`  
- `POST /webhooks/ingest` — take payload + dest, queued, `{reqId, attemptId}` back, 10rps max.

How it delivers:  
- Worker grabs job  
- POSTs via httpx, 10s timeout  
- On 2xx: success  
- Else: retry w/ delay = `2^retries * 5s`, up to 5 tries  
- On failout: lands in dead letter table

Run the tests in-memory, no setup:
```bash
uv run pytest
```