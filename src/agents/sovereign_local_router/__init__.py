"""Agent #15: Private On-Premises Sovereign Local Router (Air-Gapped Ollama / vLLM + VRAM Profiler)."""

from src.agents.sovereign_local_router.schemas import (
    DataResidencyClassification,
    QuantizationFormat,
    SovereignDeploymentMode,
    SovereignRouteInferenceRequest,
    SovereignRouteInferenceResponse,
    VRAMHardwareSizingReport,
    VRAMHardwareSizingRequest,
)
from src.agents.sovereign_local_router.service import (
    SovereignLocalRouterService,
    create_agent15_app,
)

__all__ = [
    "DataResidencyClassification",
    "QuantizationFormat",
    "SovereignDeploymentMode",
    "SovereignLocalRouterService",
    "SovereignRouteInferenceRequest",
    "SovereignRouteInferenceResponse",
    "VRAMHardwareSizingReport",
    "VRAMHardwareSizingRequest",
    "create_agent15_app",
]
