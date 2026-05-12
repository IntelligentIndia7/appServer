import hashlib
import json
from typing import Any

import redis.asyncio as redis

from app.config.settings import Settings


class ResponseCache:
    def __init__(self, client: redis.Redis, settings: Settings) -> None:
        self._r = client
        self._settings = settings

    def _key(self, parts: list[str]) -> str:
        h = hashlib.sha256("|".join(parts).encode()).hexdigest()
        return f"{self._settings.cache_key_prefix}:cache:{h}"

    async def get_json(self, parts: list[str]) -> dict[str, Any] | None:
        raw = await self._r.get(self._key(parts))
        if not raw:
            return None
        if isinstance(raw, (bytes, bytearray)):
            raw = raw.decode()
        return json.loads(raw)

    async def set_json(self, parts: list[str], value: dict[str, Any]) -> None:
        await self._r.setex(
            self._key(parts),
            self._settings.cache_ttl_seconds,
            json.dumps(value, separators=(",", ":")),
        )
