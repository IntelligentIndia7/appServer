from contextlib import asynccontextmanager

import redis.asyncio as redis
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import make_asgi_app
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.api.rest.v1 import api_router
from app.api.ws.telephony import router as ws_router
from app.config.settings import get_settings
from app.core.orchestration.service import OrchestrationService
from app.health import router as health_router
from app.integrations.circuit import CircuitBreaker
from app.integrations.guardrails.client import GuardrailsClient
from app.integrations.langgraph.client import LangGraphClient
from app.observability.logger import configure_logging, get_logger
from app.security.rate_limit import limiter
from app.state.cache import ResponseCache
from app.state.session_manager import SessionManager


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings.debug)
    log = get_logger("main")

    r = redis.from_url(settings.redis_url, decode_responses=True)
    app.state.redis = r

    gr_c = CircuitBreaker(
        failure_threshold=settings.circuit_failure_threshold,
        recovery_seconds=settings.circuit_recovery_seconds,
    )

    lg = LangGraphClient(settings)
    gr = GuardrailsClient(settings, gr_c)
    app.state.langgraph_client = lg
    app.state.guardrails_client = gr

    sessions = SessionManager(r, settings)
    cache = ResponseCache(r, settings)
    app.state.session_manager = sessions
    app.state.cache = cache
    app.state.orchestration = OrchestrationService(settings, sessions, cache, gr, lg)

    log.info("app_started", app=settings.app_name)
    yield
    await lg.aclose()
    await gr.aclose()
    await r.aclose()
    log.info("app_stopped")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, lifespan=lifespan)

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)

    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins if origins != ["*"] else ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health_router)
    app.include_router(api_router, prefix=settings.api_prefix)
    app.include_router(ws_router)

    metrics_app = make_asgi_app()
    app.mount(settings.metrics_path, metrics_app)

    return app


app = create_app()
