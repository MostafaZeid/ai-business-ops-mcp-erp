# 4-Level Repo Mastery Blueprint: `krayin/laravel-crm` (v2.2)

> **FDE Context:** This document demonstrates the **4-Level Repo Mastery** methodology applied to a real 24,200+ star open-source brownfield host (`krayin/laravel-crm`) so we can attach **Agent #3 (Lead Qualification & BANT Routing)**, **Agent #7 (Safe Text-to-SQL)**, and **Agent #10 (FastMCP Enterprise Connector)** as a clean Python AI Sidecar without polluting the core PHP/Laravel codebase.

---

## Level 1: Product Understanding & Commercial License Audit

- **Core Problem Solved:** Open-source B2B Customer Relationship Management (CRM) managing sales pipelines (`Pipeline` / `Stage`), contacts (`Person` / `Organization`), quotes (`Quote`), products (`Product`), email ingestion (`Email`), and webhook automations (`Automation`).
- **Inputs & Outputs:**
  - *Inputs:* Unstructured inbound emails, web-form submissions (`Webkul\WebForm`), manual sales entries, and webhook triggers.
  - *Outputs:* Structured `leads` rows (`lead_value`, `lead_pipeline_stage_id`, `expected_close_date`), assigned sales reps (`user_id`), and outbound webhook payloads.
- **Market Alternatives:** HubSpot / Salesforce (expensive per-seat SaaS, rigid data residency), Odoo CRM (heavy monolithic Python/XML stack), Twenty CRM (TypeScript/React). Krayin wins when mid-market clients already run a **Laravel + Vue** engineering stack or require full on-premises data sovereignty.
- **Commercial License Verdict:** **MIT License (`spdx_id: MIT`)** — 100% commercially permissive for closed-source enterprise customization, private cloud hosting, and resale without copyleft viral obligations.

---

## Level 2: Architecture & Data-Flow Anatomy

Krayin uses **Concord Modular Packages** (`packages/Webkul/*`) rather than dumping everything into Laravel's root `app/` folder:

| Module Path | Responsibility | Key Entry Points / Classes |
| :--- | :--- | :--- |
| `packages/Webkul/Lead/src` | Core Lead lifecycle, pipeline stages, monetary `lead_value`, and line-item `Product` links. | `Models/Lead.php`, `Repositories/LeadRepository.php` |
| `packages/Webkul/Contact/src` | `Person` (emails, phones, job title) and `Organization` records linked via `person_id`. | `Models/Person.php`, `Repositories/PersonRepository.php` |
| `packages/Webkul/Automation/src` | Event-driven workflows (`lead.create.after`) firing outbound HTTP Webhooks. | `Helpers/Entity/Lead.php`, `Services/WebhookService.php` |
| `packages/Webkul/Attribute/src` | Dynamic EAV (`CustomAttribute` trait) storing custom BANT fields without altering core migrations. | `Traits/CustomAttribute.php` |

### Exact `Lead.php` Fillable Contract (Verified from `v2.2` Source):
```php
protected $fillable = [
    'title',
    'description',
    'lead_value',
    'status',
    'lost_reason',
    'expected_close_date',
    'closed_at',
    'user_id',
    'person_id',
    'lead_source_id',
    'lead_type_id',
    'lead_pipeline_id',
    'lead_pipeline_stage_id',
];
```

---

## Level 3: Engineering Decisions & Production Bottlenecks

1. **EAV Custom Attributes Performance Trap (`CustomAttribute` Trait):**
   - *Design Choice:* Allows admins to add custom fields (like `bant_score` or `urgency`) from the UI without running `php artisan migrate`.
   - *Production Risk:* Heavy `JOIN` overhead on `attribute_values` when running analytical queries across 100k+ leads, and confuses naive Text-to-SQL LLMs unless flattened via a dedicated read-only SQL `VIEW`.
2. **Synchronous PHP Request Cycle vs. Slow LLM Calls:**
   - *Production Risk:* Calling an external LLM synchronously inside a Laravel Controller (`LeadController@store`) blocks PHP-FPM workers for 3–12 seconds, causing cascading `504 Gateway Timeout` errors during campaign spikes.
   - *FDE Mitigation:* Always decouple via **FastAPI Asyncio Sidecar + HMAC Webhook / Queue** (`HTTP 202 Accepted` in < 50ms).
3. **Multi-Tenant Isolation Absence:**
   - Out-of-the-box Krayin is single-tenant per database. When serving multiple enterprise subsidiaries in one AI engine, our Python Sidecar **must** enforce `tenant_id` isolation at the contract and database RLS layers.

---

## Level 4: Clean AI Agent Sidecar Implementation Plan

Instead of modifying Krayin's core `packages/Webkul/Lead` PHP files:
1. **Inbound Hook:** Krayin `WebForm` / `Email` receiver (or WhatsApp gateway) forwards raw unstructured inquiry JSON + `X-Tenant-ID` to our Python FastAPI Sidecar (`POST /api/v1/leads/qualify`).
2. **Deterministic Validation & Self-Correction (`Agent #3`):**
   - Runs under `asyncio.Semaphore(5)` concurrency guard.
   - Extracts BANT signals (`budget_usd_equiv`, `authority_confirmed`, `need_summary`, `timeline`) and line-item estimates with strict `@model_validator` rules.
   - Automatically retries up to `max_retries = 2` by feeding exact `ValidationError` feedback back into the LLM if business/math invariants fail.
3. **Krayin-Compatible Output Contract:** Transforms the validated `QualifiedLeadAssessment` directly into Krayin's `LeadRepository::create()` payload (`title`, `description`, `lead_value`, `lead_pipeline_stage_id`, `person`, `products`).
