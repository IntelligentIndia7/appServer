from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader

from app.config.settings import Settings, get_settings

_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def optional_api_key(
    settings: Settings = Depends(get_settings),
    key: str | None = Security(_api_key_header),
) -> None:
    if not settings.api_key:
        return
    if key != settings.api_key:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")
