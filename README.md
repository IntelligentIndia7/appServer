# Agentic App Server

Generic **FastAPI + WebSocket** application server for agentic **chat (REST)** and **telephony (WebSocket)**, with:

- Shared **orchestration** pipeline (guardrails → LangGraph → session/cache)
- **Redis** session store + response cache
- **REST adapter** for external guardrails service + **in-process LangGraph** execution
- **Structured logging** (structlog), **Prometheus** metrics, **SlowAPI** rate limits
- **Docker** + **Kubernetes** manifests

## Quick start

```bash
cp .env.example .env
# Install (pick one)
pip install -e ".[dev]"
# or: uv sync --extra dev

docker compose up -d redis
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Endpoints

| Surface | Method / path | Purpose |
|--------|----------------|---------|
| Chat | `POST /api/v1/chat/message` | Synchronous turn |
| Chat | `GET /api/v1/chat/sessions/{id}` | Inspect session state |
| Chat | `POST /api/v1/chat/sessions/{id}/reset` | Clear session |
| Telephony | `WebSocket /ws/telephony` | Streaming-style turn protocol |
| Ops | `GET /health/live`, `GET /health/ready` | Probes |
| Ops | `GET /metrics` | Prometheus |

Optional auth: set `API_KEY` and send `X-API-Key` on REST; for WebSocket use query `?api_key=...`.

### WebSocket protocol (summary)

JSON messages with `type`:

- `session.start` — optional `session_id`, `resume_token`
- `text.chunk` / `audio.chunk` — append text (telephony can map audio→text upstream)
- `turn.end` — run orchestration on concatenated buffer
- `heartbeat` — keepalive

Responses: `session.started`, `agent.response`, `heartbeat`, `error`.

## Configuration

See [.env.example](.env.example) for environment variables (`GUARDRAILS_*`, `REDIS_*`, etc.).

## Kubernetes

Apply manifests under [deploy/k8s/](deploy/k8s/) and set `ConfigMap` / `Secret` for URLs and `API_KEY`.

## Development

```bash
ruff check app tests
pytest
```

Opt-in **live guardrails smoke** (hits `GUARDRAILS_BASE_URL` over HTTP; requires a running guardrails service):

```bash
GUARDRAILS_LIVE_TEST=1 pytest tests/test_guardrails_live_smoke.py -v
```

## External services contract

**Guardrails** `POST {GUARDRAILS_BASE_URL}{GUARDRAILS_CHECK_PATH}`

Request JSON: `{ "text", "channel", "client_id", "metadata" }`  
Response JSON: `{ "is_safe": true|false, "reason": "..." }` (also supports `allowed`)

LangGraph is executed in-process via `app/integrations/langgraph/client.py` with a dummy stateful reply implementation that you can replace with your real graph.
