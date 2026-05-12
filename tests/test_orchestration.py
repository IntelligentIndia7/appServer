import asyncio

from app.config.settings import Settings
from app.core.orchestration.contracts import OrchestrationRequest
from app.core.orchestration.service import OrchestrationService


class _SM:
    def __init__(self) -> None:
        self.tokens: dict[str, str] = {}

    async def get_state(self, sid: str):
        return {}

    async def save_state(self, sid: str, st: dict):
        return None

    async def reset(self, sid: str):
        return None

    def new_resume_token(self) -> str:
        return "rtok-test"

    async def bind_resume_token(self, rt: str, sid: str):
        self.tokens[rt] = sid

    async def resolve_resume_token(self, rt: str):
        return self.tokens.get(rt)


class _Cache:
    async def get_json(self, parts: list[str]):
        return None

    async def set_json(self, parts: list[str], val: dict):
        return None


class _GRBlock:
    async def check(self, payload: dict):
        return {"is_safe": False, "reason": "unit"}


class _GROk:
    async def check(self, payload: dict):
        return {"is_safe": True}


class _LG:
    async def invoke(self, payload: dict):
        return {"text": "from-agent", "state": {"k": 1}}


def test_blocked_before_langgraph():
    settings = Settings(redis_url="redis://fake", guardrails_fail_open=False)
    orch = OrchestrationService(settings, _SM(), _Cache(), _GRBlock(), _LG())
    out = asyncio.run(orch.run_turn(OrchestrationRequest(text="hi", channel="chat")))
    assert out.blocked is True
    assert out.block_reason == "unit"


def test_happy_path():
    settings = Settings(redis_url="redis://fake", guardrails_fail_open=False)
    orch = OrchestrationService(settings, _SM(), _Cache(), _GROk(), _LG())
    out = asyncio.run(orch.run_turn(OrchestrationRequest(text="hello", channel="chat")))
    assert out.blocked is False
    assert out.text == "from-agent"
    assert out.session_id
