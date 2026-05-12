import json
import secrets
from typing import Any

import redis.asyncio as redis

from app.config.settings import Settings


class SessionManager:
    def __init__(self, client: redis.Redis, settings: Settings) -> None:
        self._r = client
        self._settings = settings

    def _key(self, session_id: str) -> str:
        return f"{self._settings.cache_key_prefix}:session:{session_id}"

    async def get_state(self, session_id: str) -> dict[str, Any]:
        raw = await self._r.get(self._key(session_id))
        if not raw:
            return {}
        if isinstance(raw, (bytes, bytearray)):
            raw = raw.decode()
        return json.loads(raw)

    async def save_state(self, session_id: str, state: dict[str, Any]) -> None:
        await self._r.setex(
            self._key(session_id),
            self._settings.session_ttl_seconds,
            json.dumps(state, separators=(",", ":")),
        )

    async def reset(self, session_id: str) -> None:
        await self._r.delete(self._key(session_id))

    def new_resume_token(self) -> str:
        return secrets.token_urlsafe(32)

    async def bind_resume_token(self, resume_token: str, session_id: str) -> None:
        k = f"{self._settings.cache_key_prefix}:resume:{resume_token}"
        await self._r.setex(k, self._settings.session_ttl_seconds, session_id)

    async def resolve_resume_token(self, resume_token: str) -> str | None:
        k = f"{self._settings.cache_key_prefix}:resume:{resume_token}"
        sid = await self._r.get(k)
        if sid is None:
            return None
        if isinstance(sid, (bytes, bytearray)):
            return sid.decode()
        return str(sid)
