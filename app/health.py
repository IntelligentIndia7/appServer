from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from app.config.settings import Settings, get_settings

router = APIRouter(tags=["health"])


@router.get("/health/live")
async def live():
    return {"status": "ok"}


@router.get("/health/ready")
async def ready(request: Request, settings: Settings = Depends(get_settings)):
    redis = getattr(request.app.state, "redis", None)
    if redis is None:
        return JSONResponse(
            {"status": "not_ready", "redis": "not_configured"},
            status_code=503,
        )
    try:
        await redis.ping()
    except Exception as e:  # noqa: BLE001
        return JSONResponse(
            {"status": "not_ready", "redis": str(e)},
            status_code=503,
        )
    return {"status": "ok", "redis": True, "app": settings.app_name}
