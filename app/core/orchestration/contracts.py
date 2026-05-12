from typing import Any, Literal

from pydantic import BaseModel, Field

Channel = Literal["telephony", "chat"]


class OrchestrationRequest(BaseModel):
    session_id: str | None = None
    resume_token: str | None = None
    client_id: str = "default"
    channel: Channel = "chat"
    text: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)
    correlation_id: str | None = None
    idempotency_key: str | None = None


class OrchestrationResponse(BaseModel):
    text: str
    session_id: str
    resume_token: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    correlation_id: str | None = None
    blocked: bool = False
    block_reason: str | None = None


class WSEnvelope(BaseModel):
    type: str
    session_id: str | None = None
    correlation_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
