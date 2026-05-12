import json
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.orchestration.contracts import OrchestrationRequest, WSEnvelope
from app.core.orchestration.service import OrchestrationService
from app.observability.logger import get_logger, new_correlation_id

router = APIRouter(tags=["telephony"])
log = get_logger("ws.telephony")


def _verify_api_key_ws(websocket: WebSocket, api_key: str | None) -> bool:
    if not api_key:
        return True
    q = websocket.query_params.get("api_key")
    return q == api_key


@router.websocket("/ws/telephony")
async def telephony_ws(websocket: WebSocket):
    from app.config.settings import get_settings

    settings = get_settings()
    if not _verify_api_key_ws(websocket, settings.api_key):
        await websocket.close(code=4401)
        return

    await websocket.accept()
    orch: OrchestrationService = websocket.app.state.orchestration

    buffer_text: list[str] = []
    session_id: str | None = None
    correlation_id = new_correlation_id()

    async def send(t: str, payload: dict[str, Any] | None = None):
        env = WSEnvelope(
            type=t,
            session_id=session_id,
            correlation_id=correlation_id,
            payload=payload or {},
        )
        await websocket.send_text(env.model_dump_json())

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await send("error", {"code": "invalid_json"})
                continue

            mtype = msg.get("type")
            correlation_id = msg.get("correlation_id") or correlation_id

            if mtype == "heartbeat":
                await send("heartbeat", {"ts": msg.get("ts")})
                continue

            if mtype == "session.start":
                session_id = msg.get("session_id")
                resume_token = msg.get("resume_token")
                if resume_token and not session_id:
                    sm = websocket.app.state.session_manager
                    resolved = await sm.resolve_resume_token(str(resume_token))
                    if resolved:
                        session_id = resolved
                await send(
                    "session.started",
                    {"session_id": session_id, "resume_token": resume_token},
                )
                continue

            if mtype in ("text.chunk", "audio.chunk"):
                chunk = msg.get("text") or (msg.get("payload") or {}).get("text", "")
                if chunk:
                    buffer_text.append(str(chunk))
                continue

            if mtype == "turn.end":
                text = "".join(buffer_text).strip()
                buffer_text.clear()
                if not text:
                    await send("error", {"code": "empty_turn"})
                    continue
                req = OrchestrationRequest(
                    session_id=session_id,
                    client_id=str(msg.get("client_id", "telephony")),
                    channel="telephony",
                    text=text,
                    metadata=dict(msg.get("metadata") or {}),
                    correlation_id=correlation_id,
                )
                try:
                    out = await orch.run_turn(req)
                except Exception as e:  # noqa: BLE001
                    await send("error", {"code": "orchestration_failed", "detail": str(e)})
                    continue

                session_id = out.session_id
                if out.blocked:
                    await send(
                        "agent.response",
                        {"blocked": True, "reason": out.block_reason, "text": ""},
                    )
                else:
                    await send(
                        "agent.response",
                        {
                            "text": out.text,
                            "metadata": out.metadata,
                            "resume_token": out.resume_token,
                        },
                    )
                continue

            await send("error", {"code": "unknown_type", "type": mtype})

    except WebSocketDisconnect:
        log.info("ws_disconnected", correlation_id=correlation_id)
