import time
import uuid

import httpx

from app.config.settings import Settings
from app.core.orchestration.contracts import OrchestrationRequest, OrchestrationResponse
from app.integrations.guardrails.client import GuardrailsClient
from app.integrations.langgraph.client import LangGraphClient
from app.observability.logger import get_logger
from app.observability.metrics import LATENCY, REQUESTS
from app.state.cache import ResponseCache
from app.state.session_manager import SessionManager


class OrchestrationService:
    def __init__(
        self,
        settings: Settings,
        sessions: SessionManager,
        cache: ResponseCache,
        guardrails: GuardrailsClient,
        langgraph: LangGraphClient,
    ) -> None:
        self._settings = settings
        self._sessions = sessions
        self._cache = cache
        self._guardrails = guardrails
        self._langgraph = langgraph
        self._log = get_logger("orchestration")

    def _new_session_id(self) -> str:
        return str(uuid.uuid4())

    async def run_turn(self, req: OrchestrationRequest) -> OrchestrationResponse:
        t0 = time.perf_counter()
        correlation_id = req.correlation_id or str(uuid.uuid4())
        session_id = req.session_id
        resume_token: str | None = None

        try:
            if req.resume_token and not session_id:
                resolved = await self._sessions.resolve_resume_token(req.resume_token)
                if resolved:
                    session_id = resolved

            if not session_id:
                session_id = self._new_session_id()
                resume_token = self._sessions.new_resume_token()
                await self._sessions.bind_resume_token(resume_token, session_id)

            cache_parts = [
                session_id,
                req.channel,
                req.text,
                req.idempotency_key or "",
            ]
            if req.idempotency_key:
                cached = await self._cache.get_json(cache_parts)
                if cached and isinstance(cached.get("text"), str):
                    REQUESTS.labels(req.channel, "cache_hit").inc()
                    return OrchestrationResponse(
                        text=cached["text"],
                        session_id=session_id,
                        resume_token=cached.get("resume_token") or resume_token,
                        metadata=cached.get("metadata") or {},
                        correlation_id=correlation_id,
                    )

            gr_payload = {
                "text": req.text,
                "channel": req.channel,
                "client_id": req.client_id,
                "metadata": req.metadata,
            }
            gr: dict
            try:
                gr = await self._guardrails.check(gr_payload)
            except RuntimeError as e:
                if str(e) == "guardrails_circuit_open" and self._settings.guardrails_fail_open:
                    gr = {"allowed": True, "reason": "fail_open_circuit"}
                else:
                    raise
            except httpx.HTTPError:
                if self._settings.guardrails_fail_open:
                    gr = {"allowed": True, "reason": "fail_open_http"}
                else:
                    raise

            is_safe = gr.get("is_safe")
            if is_safe is None:
                is_safe = gr.get("allowed", True)

            if not bool(is_safe):
                REQUESTS.labels(req.channel, "blocked").inc()
                return OrchestrationResponse(
                    text="",
                    session_id=session_id,
                    resume_token=resume_token,
                    metadata={"guardrails": gr},
                    correlation_id=correlation_id,
                    blocked=True,
                    block_reason=str(gr.get("reason", "policy")),
                )

            prior = await self._sessions.get_state(session_id)
            lg_payload = {
                "session_id": session_id,
                "channel": req.channel,
                "input": {"text": req.text, "metadata": req.metadata},
                "state": prior,
            }
            lg_out = await self._langgraph.invoke(lg_payload)
            text = str(lg_out.get("text") or lg_out.get("output") or "")
            new_state = lg_out.get("state") if isinstance(lg_out.get("state"), dict) else prior
            await self._sessions.save_state(session_id, new_state or {})

            meta_extra = {
                k: v
                for k, v in lg_out.items()
                if k not in ("text", "output", "state")
            }
            out = OrchestrationResponse(
                text=text,
                session_id=session_id,
                resume_token=resume_token,
                metadata={"langgraph": meta_extra},
                correlation_id=correlation_id,
            )
            await self._cache.set_json(
                cache_parts,
                {
                    "text": text,
                    "metadata": out.metadata,
                    "resume_token": resume_token,
                },
            )
            REQUESTS.labels(req.channel, "ok").inc()
            return out
        except Exception as e:
            REQUESTS.labels(req.channel, "error").inc()
            self._log.error("orchestration_failed", error=str(e), correlation_id=correlation_id)
            raise
        finally:
            LATENCY.labels(req.channel).observe(time.perf_counter() - t0)
