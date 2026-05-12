import time
from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.config.settings import Settings
from app.integrations.circuit import CircuitBreaker
from app.observability.metrics import DEP_LATENCY


class GuardrailsClient:
    def __init__(self, settings: Settings, circuit: CircuitBreaker) -> None:
        self._settings = settings
        self._circuit = circuit
        self._client = httpx.AsyncClient(
            base_url=settings.guardrails_base_url.rstrip("/"),
            timeout=httpx.Timeout(settings.guardrails_timeout_seconds),
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=8),
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.NetworkError)),
    )
    async def check(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not self._circuit.allow():
            raise RuntimeError("guardrails_circuit_open")
        path = self._settings.guardrails_check_path
        if not path.startswith("/"):
            path = "/" + path
        t0 = time.perf_counter()
        try:
            r = await self._client.post(path, json=payload)
            r.raise_for_status()
            self._circuit.record_success()
            return r.json()
        except Exception:
            self._circuit.record_failure()
            raise
        finally:
            DEP_LATENCY.labels("guardrails").observe(time.perf_counter() - t0)
