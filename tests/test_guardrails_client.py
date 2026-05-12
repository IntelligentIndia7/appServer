"""Unit tests for GuardrailsClient only (HTTP adapter + circuit)."""

import asyncio
from unittest.mock import AsyncMock

import httpx
import pytest

from app.config.settings import Settings
from app.integrations.circuit import CircuitBreaker
from app.integrations.guardrails.client import GuardrailsClient


def _gr_request(method: str, path: str) -> httpx.Request:
    return httpx.Request(method, f"http://guardrails.test{path}")


def test_guardrails_check_success_posts_payload_and_returns_json(monkeypatch):
    settings = Settings(
        guardrails_base_url="http://guardrails.test",
        guardrails_check_path="/check",
    )
    circuit = CircuitBreaker(failure_threshold=99, recovery_seconds=1.0)
    client = GuardrailsClient(settings, circuit)
    payload = {
        "text": "hello world",
        "channel": "chat",
        "client_id": "unit-test",
        "metadata": {"source": "test"},
    }

    async def fake_post(path: str, json=None, **kwargs):
        assert path == "/check"
        assert json == payload
        return httpx.Response(
            200,
            json={"is_safe": True, "reason": "ok"},
            request=_gr_request("POST", path),
        )

    monkeypatch.setattr(client._client, "post", fake_post)

    async def run():
        try:
            return await client.check(payload)
        finally:
            await client.aclose()

    out = asyncio.run(run())
    assert out["is_safe"] is True
    assert out["reason"] == "ok"


def test_guardrails_check_uses_allowed_when_service_returns_legacy_field(monkeypatch):
    settings = Settings(
        guardrails_base_url="http://guardrails.test",
        guardrails_check_path="/check",
    )
    circuit = CircuitBreaker(failure_threshold=99, recovery_seconds=1.0)
    client = GuardrailsClient(settings, circuit)

    req = _gr_request("POST", "/check")
    monkeypatch.setattr(
        client._client,
        "post",
        AsyncMock(
            return_value=httpx.Response(
                200,
                json={"allowed": False, "reason": "blocked"},
                request=req,
            )
        ),
    )

    async def run():
        try:
            return await client.check({"text": "x", "channel": "chat", "client_id": "c"})
        finally:
            await client.aclose()

    out = asyncio.run(run())
    assert out["allowed"] is False
    assert out["reason"] == "blocked"


def test_guardrails_check_raises_when_circuit_open():
    settings = Settings(
        guardrails_base_url="http://guardrails.test",
        guardrails_check_path="/check",
    )
    circuit = CircuitBreaker(failure_threshold=1, recovery_seconds=3600.0)
    circuit.record_failure()
    client = GuardrailsClient(settings, circuit)

    async def run():
        try:
            return await client.check({"text": "x", "channel": "chat", "client_id": "c"})
        finally:
            await client.aclose()

    with pytest.raises(RuntimeError, match="guardrails_circuit_open"):
        asyncio.run(run())


def test_guardrails_check_propagates_http_error(monkeypatch):
    settings = Settings(
        guardrails_base_url="http://guardrails.test",
        guardrails_check_path="/check",
    )
    circuit = CircuitBreaker(failure_threshold=99, recovery_seconds=1.0)
    client = GuardrailsClient(settings, circuit)

    async def fake_post(path: str, json=None, **kwargs):
        return httpx.Response(
            503,
            json={"detail": "unavailable"},
            request=_gr_request("POST", path),
        )

    monkeypatch.setattr(client._client, "post", fake_post)

    async def run():
        try:
            return await client.check({"text": "x", "channel": "chat", "client_id": "c"})
        finally:
            await client.aclose()

    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(run())
