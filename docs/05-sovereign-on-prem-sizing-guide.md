# Sovereign On-Premises Air-Gapped AI & GPU VRAM Sizing Guide (`Sovereign Local Router` — Release)

## 1. Executive Purpose
Regulated enterprises in banking, defense, healthcare, and government ministries frequently prohibit sending raw financial contracts, national IDs, or ERP tables to public cloud APIs. **Sovereign Local Router (`agent_15_sovereign_local_router`)** provides:
1. **Strict Zero-Egress Policy Enforcement:** Under `AIR_GAPPED_STRICT` or `REGULATED_CONFIDENTIAL_SOVEREIGN`, outbound calls to external cloud LLM endpoints are deterministically blocked before any network socket opens.
2. **Air-Gapped Docker Network (`sovereign-airgapped.compose.yml`):** Sets `internal: true` on the Docker bridge connecting `postgres_sovereign`, `ollama_sovereign`, and `ops_ai_sovereign_portal`.
3. **Deterministic GPU VRAM Capacity Calculator:** Prevents Out-of-Memory (`CUDA OOM`) production incidents by calculating exact weight memory, scaled KV-cache footprint, and CUDA overhead across quantization tiers.

---

## 2. Deterministic VRAM Sizing Reference Matrix (`8,192` Context Window, `4` Concurrent Users)

| Model Size | Quantization | Weights (GB) | KV Cache + Overhead (GB) | Total Required VRAM | Recommended Production GPU |
| :---: | :---: | :---: | :---: | :---: | :--- |
| **7B** (`Qwen 2.5`) | `INT4_AWQ` | `3.85 GB` | `1.92 GB + 1.50 GB` | **`7.27 GB`** | `1x NVIDIA L4 / RTX 4090 (24 GB VRAM)` |
| **14B** (`Qwen 2.5`) | `FP8` | `14.00 GB` | `3.84 GB + 1.78 GB` | **`19.62 GB`** | `1x NVIDIA L4 / RTX 4090 (24 GB VRAM)` |
| **32B** (`Qwen 2.5`) | `INT4_AWQ` | `17.60 GB` | `8.78 GB + 2.64 GB` | **`29.02 GB`** | `1x NVIDIA L40S / A40 (48 GB VRAM)` |
| **70B** (`Llama 3.3`) | `INT4_AWQ` | `38.50 GB` | `19.20 GB + 5.77 GB` | **`63.47 GB`** | `1x NVIDIA A100 / H100 (80 GB VRAM)` |
| **70B** (`Llama 3.3`) | `FP16` | `140.00 GB` | `19.20 GB + 15.92 GB` | **`175.12 GB`** | `3x NVIDIA H100 80GB (240 GB Tensor Parallel Cluster)` |
