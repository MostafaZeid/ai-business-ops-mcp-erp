"""Strict Pydantic v2 Contracts for Agent #15 (`Sovereign On-Premises Air-Gapped Local Router`).

Supports banking, defense, healthcare, and government deployments where regulated data must never
leave the private VPC or air-gapped datacenter (`AIR_GAPPED_STRICT` + `REGULATED_CONFIDENTIAL_SOVEREIGN`).
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class QuantizationFormat(StrEnum):
    FP16 = "FP16"
    FP8 = "FP8"
    INT4_AWQ = "INT4_AWQ"
    Q4_K_M_GGUF = "Q4_K_M_GGUF"


class SovereignDeploymentMode(StrEnum):
    AIR_GAPPED_STRICT = "AIR_GAPPED_STRICT"
    HYBRID_PREFER_LOCAL = "HYBRID_PREFER_LOCAL"
    CLOUD_PRIMARY_LOCAL_FALLBACK = "CLOUD_PRIMARY_LOCAL_FALLBACK"


class DataResidencyClassification(StrEnum):
    PUBLIC_COMMERCIAL = "PUBLIC_COMMERCIAL"
    INTERNAL_OPERATIONAL = "INTERNAL_OPERATIONAL"
    REGULATED_CONFIDENTIAL_SOVEREIGN = "REGULATED_CONFIDENTIAL_SOVEREIGN"


class VRAMHardwareSizingRequest(BaseModel):
    """Input parameters for deterministic GPU VRAM & throughput capacity planning."""

    model_params_billions: float = Field(default=7.0, gt=0.5, le=405.0)
    quantization: QuantizationFormat = Field(default=QuantizationFormat.INT4_AWQ)
    context_window_tokens: int = Field(default=8192, ge=1024, le=131072)
    concurrent_users: int = Field(default=4, ge=1, le=256)
    kv_cache_bits: int = Field(default=16, description="16 for FP16 KV cache or 8 for FP8 KV cache")


class VRAMHardwareSizingReport(BaseModel):
    """Exact deterministic GPU memory & hardware sizing recommendation."""

    model_params_billions: float
    quantization: QuantizationFormat
    context_window_tokens: int
    concurrent_users: int
    kv_cache_bits: int
    weights_vram_gb: float
    kv_cache_vram_gb: float
    cuda_overhead_gb: float
    total_required_vram_gb: float
    fits_single_24gb_gpu: bool
    recommended_gpu_sku_en: str
    recommended_gpu_sku_ar: str
    estimated_tokens_per_sec: float


class SovereignRouteInferenceRequest(BaseModel):
    """Inbound sovereign inference & residency routing request."""

    tenant_id: str = Field(default="TENANT_KSA_01", min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    prompt: str = Field(..., min_length=3, max_length=2000)
    data_classification: DataResidencyClassification = Field(
        default=DataResidencyClassification.REGULATED_CONFIDENTIAL_SOVEREIGN
    )
    deployment_mode: SovereignDeploymentMode = Field(
        default=SovereignDeploymentMode.AIR_GAPPED_STRICT
    )
    local_model_tag: str = Field(default="qwen2.5:7b-instruct-q4_K_M", min_length=2, max_length=120)
    language: str = Field(default="ar")
    model_params_billions: float = Field(default=7.0, gt=0.5, le=405.0)
    quantization: QuantizationFormat = Field(default=QuantizationFormat.INT4_AWQ)


class SovereignRouteInferenceResponse(BaseModel):
    """Honest, auditable sovereign routing receipt with zero-egress proof and VRAM profile."""

    tenant_id: str
    deployment_mode: SovereignDeploymentMode
    data_classification: DataResidencyClassification
    external_egress_blocked: bool
    pii_redacted_count: int = 0
    sanitized_prompt: str
    selected_runtime: str = Field(
        description="OLLAMA_LOCAL_LIVE | VLLM_LOCAL_LIVE | SOVEREIGN_ON_PREM_DETERMINISTIC | GEMINI_CLOUD_LIVE"
    )
    live_local_daemon_detected: bool
    model_executed: str
    grounded_response_ar: str
    grounded_response_en: str
    vram_profile: VRAMHardwareSizingReport
    processing_ms: float = 0.0
