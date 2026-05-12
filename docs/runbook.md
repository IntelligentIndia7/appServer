# Operations runbook

## Dependencies

- **Redis**: session + cache (`REDIS_URL`).
- **LangGraph service**: `POST {LANGGRAPH_BASE_URL}{LANGGRAPH_INVOKE_PATH}`.
- **Guardrails service**: `POST {GUARDRAILS_BASE_URL}{GUARDRAILS_CHECK_PATH}`.

## Probes

- **Liveness**: `GET /health/live` — process up.
- **Readiness**: `GET /health/ready` — Redis ping succeeds.

## Metrics

- `GET /metrics` — Prometheus scrape target.

## Failure modes

- **Guardrails down**: returns 502/exception unless `GUARDRAILS_FAIL_OPEN=true`.
- **LangGraph down**: circuit opens after repeated failures; requests error until recovery window elapses.
- **Redis down**: readiness fails; Kubernetes stops routing traffic.

## Scaling

- Scale Deployment replicas; ensure Redis can handle connection count.
- Consider external Redis (managed) for HA.
