from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.config.settings import Settings, get_settings
from app.core.orchestration.contracts import OrchestrationRequest, OrchestrationResponse
from app.core.orchestration.service import OrchestrationService
from app.security.auth import optional_api_key
from app.security.rate_limit import limiter

router = APIRouter(prefix="/chat", tags=["chat"])

_rate = f"{get_settings().rate_limit_per_minute}/minute"


class ChatMessageBody(BaseModel):
    session_id: str | None = None
    resume_token: str | None = None
    client_id: str = "web"
    text: str
    metadata: dict = Field(default_factory=dict)
    correlation_id: str | None = None
    idempotency_key: str | None = None


def _orch(request: Request) -> OrchestrationService:
    return request.app.state.orchestration


@router.post("/message", response_model=OrchestrationResponse)
@limiter.limit(_rate)
async def post_message(
    request: Request,
    body: ChatMessageBody,
    settings: Settings = Depends(get_settings),
    _: None = Depends(optional_api_key),
    orch: OrchestrationService = Depends(_orch),
):
    _ = settings  # reserved for per-route settings / audit
    req = OrchestrationRequest(
        session_id=body.session_id,
        resume_token=body.resume_token,
        client_id=body.client_id,
        channel="chat",
        text=body.text,
        metadata=body.metadata,
        correlation_id=body.correlation_id,
        idempotency_key=body.idempotency_key,
    )
    return await orch.run_turn(req)


@router.get("/sessions/{session_id}")
async def get_session(
    session_id: str,
    request: Request,
    _: None = Depends(optional_api_key),
):
    sm = request.app.state.session_manager
    state = await sm.get_state(session_id)
    return {"session_id": session_id, "state": state}


@router.post("/sessions/{session_id}/reset")
async def reset_session(
    session_id: str,
    request: Request,
    _: None = Depends(optional_api_key),
):
    sm = request.app.state.session_manager
    await sm.reset(session_id)
    return {"session_id": session_id, "reset": True}
