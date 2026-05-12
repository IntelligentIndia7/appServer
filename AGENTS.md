# Agent guidelines

- **Architecture**: Keep transport (REST / WebSocket) thin; shared logic lives in `app/core/orchestration/`.
- **Integrations**: External LangGraph and guardrails stay behind `app/integrations/*/client.py`.
- **Config**: Use `pydantic-settings` (`app/config/settings.py`); never read `os.environ` directly in business logic.
- **Logging**: Use `structlog` via `app.observability.logger.get_logger`.
- **Tests**: Prefer unit tests for orchestration; integration tests may monkeypatch Redis + HTTP clients.
