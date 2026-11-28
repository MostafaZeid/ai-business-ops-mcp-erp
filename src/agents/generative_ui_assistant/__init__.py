"""Agent #13: Server-Driven Generative UI Executive Assistant (`FastAPI SSE` + `Vue 3 Component Schema`)."""

from src.agents.generative_ui_assistant.schemas import (
    AllowedGenUIComponent,
    GenUIActionCallbackRequest,
    GenUIActionCallbackResponse,
    GenUIComponentEnvelope,
    GenUIExecutiveStreamRequest,
    GenUISSEEventType,
)
from src.agents.generative_ui_assistant.service import (
    GenerativeUIExecutiveAssistantService,
    app,
    create_agent13_app,
)

__all__ = [
    "AllowedGenUIComponent",
    "GenUIActionCallbackRequest",
    "GenUIActionCallbackResponse",
    "GenUIComponentEnvelope",
    "GenUIExecutiveStreamRequest",
    "GenUISSEEventType",
    "GenerativeUIExecutiveAssistantService",
    "app",
    "create_agent13_app",
]
