from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.health import router as health_router


@pytest.fixture()
def app_client():
    app = FastAPI()
    app.include_router(health_router)
    r = AsyncMock()
    r.ping = AsyncMock(return_value=True)
    app.state.redis = r
    with TestClient(app) as c:
        yield c


def test_live(app_client):
    r = app_client.get("/health/live")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_ready_ok(app_client):
    r = app_client.get("/health/ready")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["redis"] is True


def test_ready_redis_failure():
    app = FastAPI()
    app.include_router(health_router)
    r = AsyncMock()
    r.ping = AsyncMock(side_effect=RuntimeError("down"))
    app.state.redis = r
    with TestClient(app) as c:
        resp = c.get("/health/ready")
    assert resp.status_code == 503
