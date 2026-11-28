# Sandboxed Browser RPA Threat Model & Server-Driven Generative UI Report (`Release`)
*(Project 2 Completion — Playwright Portal RPA Legacy Portal Playwright RPA + Vue 3 SSE Cockpit FastAPI SSE & Vue 3 Generative UI)*

## 1. Executive Summary
Enterprise customers in logistics, manufacturing, healthcare, and government routinely rely on **legacy web portals without JSON/REST APIs** (cookie/session HTML tables and forms). Meanwhile, executives reject wall-of-text chatbot interfaces when reviewing financial tables or signing off on high-value ERP & customs operations.

In **Release**, we completed **Project 2 (AI Business Operations & Multi-Agent ERP Platform)** by engineering:
1. **Playwright Portal RPA (`agent_8_legacy_portal_browser_rpa`)**: A **Sandboxed Headless Playwright Browser Agent** orchestrated by `LangGraph` + `SQLAlchemyCheckpointSaver` that logs into `legacy_portal_mock` using Vault-injected credentials, scrapes `#shipments-table`, fills customs declarations, captures a **Pre-Submit PNG Screenshot**, pauses via `interrupt()` before clicking the irreversible HTML submit button, and verifies the post-submit DOM table upon executive approval.
2. **Vue 3 SSE Cockpit (`agent_13_generative_ui_assistant`) + Unified Vue 3 Cockpit (`src/portal_app.py`)**: A **Zero-XSS Server-Driven Generative UI (`SSE`)** gateway streaming typed `GenUIComponentEnvelope` payloads into 4 whitelisted `Vue 3` components (`FinancialDataTableCard`, `CompetitorVarianceMatrixCard`, `ProcurementApprovalCard`, `CustomsClearanceHITLCard`) with bidirectional Shared-State callbacks.

---

## 2. Browser RPA Sandbox Threat Model (`Defense-in-Depth`)

| Threat Vector | Why Standard Docker / Naive RPA Fails | Enforced Engineering Control in `Playwright Portal RPA` | Verified Test Result |
| :--- | :--- | :--- | :---: |
| **1. SSRF & Cloud Metadata Exfiltration (`169.254.169.254` / `file://`)** | Prompt-injected page text or poisoned parameters redirect headless Chromium to read AWS/GCP IAM tokens or local `/etc/passwd`. | Dual-layer `validate_portal_egress_url()` + Playwright `context.route("**/*")` aborting non-`http/https` schemes, link-local/metadata IPs, and non-whitelisted hosts (`ALLOWED_PORTAL_HOSTS`). In production clusters, browser workers run inside **Firecracker MicroVMs (`E2B`) / `gVisor`** so Chromium never shares the host Linux kernel. | **`BLOCKED_EGRESS_FIREWALL` (`100%` SSRF & `file://` Aborted)** |
| **2. Credential Leakage in Prompts, Checkpoints & Telemetry** | Passing `username`/`password` in LLM tool arguments leaks raw secrets into LangGraph checkpoints and Langfuse spans. | `SecretVaultCredentialInjector` accepts only an opaque `RPAVaultCredentialAlias` (`VAULT_LEGACY_CUSTOMS_KSA`); raw credentials resolve exclusively inside the isolated DOM `page.fill()` driver. | **`0` Raw Secrets in State JSON or Spans** |
| **3. Irreversible External Form Submission** | Autonomous browser agents accidentally submit wrong duty figures or duplicate government filings with no undo API. | Mandatory **2-Phase LangGraph `interrupt()`** (`stage_browser_form -> await_final_submit_hitl -> execute_or_abort_submit`) + Pre-Submit PNG Screenshot + DOM table idempotency check before clicking `<button type="submit">`. | **`PAUSED_AWAITING_SUBMIT_HITL` + Verified PNG** |
| **4. Cross-Tenant PO Spoofing & Unauthorized Sign-Off** | User in `TENANT_KSA_01` stages customs clearance for `PO-UAE-2001` or `EMPLOYEE` clicks Submit. | Pre-flight RLS PO & Supplier Blacklist verification + server-side `employees_hr` RBAC check (`MANAGER`, `FINANCE_ADMIN`, `CTO`). | **`HTTP 403` / `PermissionError` Enforced** |

---

## 3. Server-Driven Generative UI Contract (`FastAPI SSE` <-> `Vue 3`)

| Streamed Component (`AllowedGenUIComponent`) | Backing Project 2 Agent | Interactive Shared-State Capabilities |
| :--- | :---: | :--- |
| **`FinancialDataTableCard`** | `Safe Text-to-SQL Analyst` (`Safe Text-to-SQL`) | Displays verified AST-rewritten SQL, defense audit badges, and live relational rows. |
| **`CompetitorVarianceMatrixCard`** | `Market Intelligence Graph` (`LangGraph Multi-Agent`) | Renders bilingual SKU price-gap `%` variance table, stockout opportunities, and target prices. |
| **`ProcurementApprovalCard`** | `FastMCP ERP & Krayin Bridge` (`FastMCP + Krayin CRM`) | Renders staged `> 25,000 SAR/AED` PO with **Approve**, **Modify Qty (-2 Units)**, and **Reject** buttons synced to ERP & Krayin Quote. |
| **`CustomsClearanceHITLCard`** | `Playwright Portal RPA` (`Playwright Browser RPA`) | Embeds live **Pre-Submit / Post-Submit PNG Screenshots** and **Approve Final Submit / Abort** buttons that wake the paused LangGraph RPA thread! |
