from typing import Any

from app.config.settings import Settings


class LangGraphClient:
    """
    In-process LangGraph adapter.

    This keeps the orchestration contract stable (`invoke(payload)`) while allowing
    the graph logic to live in this app server. The implementation below is a
    minimal dummy graph that you can replace with a real LangGraph compiled graph.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def aclose(self) -> None:
        # No-op for in-process execution; kept for lifecycle parity.
        return None

    async def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:
        state = payload.get("state") if isinstance(payload.get("state"), dict) else {}
        user_text = (
            payload.get("input", {}).get("text", "")
            if isinstance(payload.get("input"), dict)
            else ""
        )
        session_id = str(payload.get("session_id", "unknown"))
        channel = str(payload.get("channel", "chat"))

        # Dummy graph state update: track turn count and last input.
        turns = int(state.get("turn_count", 0)) + 1
        new_state = {
            **state,
            "turn_count": turns,
            "last_user_text": user_text,
            "last_channel": channel,
        }

        # Dummy graph output: this is where a real compiled LangGraph would run.
        reply = (
            f"{self._settings.langgraph_dummy_prefix} session={session_id} channel={channel} "
            f"turn={turns} | You said: {user_text}"
        )

        return {
            "text": reply,
            "state": new_state,
            "node": "dummy_reply_node",
        }
