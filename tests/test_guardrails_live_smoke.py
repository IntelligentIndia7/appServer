"""Opt-in live HTTP smoke against a real guardrails service.

Set ``GUARDRAILS_LIVE_TEST=1`` (and point ``GUARDRAILS_BASE_URL`` / ``GUARDRAILS_CHECK_PATH``
at a running instance) before running pytest. Default ``pytest`` in CI stays fully mocked.
"""

import asyncio
import os

import pytest

from app.config.settings import Settings
from app.integrations.circuit import CircuitBreaker
from app.integrations.guardrails.client import GuardrailsClient


def _live_enabled() -> bool:
    return os.getenv("GUARDRAILS_LIVE_TEST", "").lower() in ("1", "true", "yes")


@pytest.mark.integration
@pytest.mark.skipif(
    not _live_enabled(),
    reason="Set GUARDRAILS_LIVE_TEST=1 to POST to a real guardrails service",
)
def test_guardrails_live_smoke_check_returns_expected_shape():
    settings = Settings()
    circuit = CircuitBreaker(failure_threshold=99, recovery_seconds=1.0)
    client = GuardrailsClient(settings, circuit)
    payload = {
        "text": "smoke test hello",
        "channel": "chat",
        "client_id": "pytest-live-smoke",
        "metadata": {"source": "test_guardrails_live_smoke"},
    }

    async def run():
        try:
            return await client.check(payload)
        finally:
            await client.aclose()

    out = asyncio.run(run())
    assert isinstance(out, dict)
    assert "is_safe" in out or "allowed" in out, (
        f"guardrails JSON missing is_safe/allowed; keys={list(out.keys())}"
    )
