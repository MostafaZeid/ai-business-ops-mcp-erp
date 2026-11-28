"""Strict Pydantic Contracts for Agent #7 (`Safe Text-to-SQL Business Analyst`).

Captures full forensic audit metadata across all 4 Zero-Trust SQL security layers:
1. Layer 1: Read-Only DB Role (`fde_readonly_analyst` on Postgres / `query_only + set_authorizer` on SQLite)
2. Layer 2: `sqlglot` AST Statement, Table Whitelist, Set-Operation (`UNION`) & Function Guard
3. Layer 3: Mandatory Multi-Tenant Isolation (`Postgres RLS` + AST-level `tenant_id` predicate injection)
4. Layer 4: Hard Row Ceiling (`LIMIT <= 100`) & Execution Statement Timeout (`statement_timeout_ms`)
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class SQLVerdictStatus(StrEnum):
    EXECUTED_SAFE = "EXECUTED_SAFE"
    BLOCKED_PROMPT_INJECTION = "BLOCKED_PROMPT_INJECTION"
    BLOCKED_AST_VIOLATION = "BLOCKED_AST_VIOLATION"
    BLOCKED_TABLE_FORBIDDEN = "BLOCKED_TABLE_FORBIDDEN"
    BLOCKED_CROSS_TENANT_ATTEMPT = "BLOCKED_CROSS_TENANT_ATTEMPT"
    BLOCKED_DB_AUTHORIZER = "BLOCKED_DB_AUTHORIZER"
    BLOCKED_TIMEOUT = "BLOCKED_TIMEOUT"


class SQLRejectionCategory(StrEnum):
    NONE = "NONE"
    PROMPT_SQL_INJECTION = "PROMPT_SQL_INJECTION"
    MULTI_STATEMENT_STACKING = "MULTI_STATEMENT_STACKING"
    NON_SELECT_STATEMENT = "NON_SELECT_STATEMENT"
    SET_OPERATION_UNION_BLOCKED = "SET_OPERATION_UNION_BLOCKED"
    FORBIDDEN_TABLE_OR_CATALOG = "FORBIDDEN_TABLE_OR_CATALOG"
    DANGEROUS_SQL_FUNCTION = "DANGEROUS_SQL_FUNCTION"
    TAUTOLOGY_OR_COMMENT_SMUGGLING = "TAUTOLOGY_OR_COMMENT_SMUGGLING"
    CROSS_TENANT_SPOOFING = "CROSS_TENANT_SPOOFING"
    DB_READONLY_AUTHORIZER_BLOCK = "DB_READONLY_AUTHORIZER_BLOCK"
    STATEMENT_TIMEOUT_EXCEEDED = "STATEMENT_TIMEOUT_EXCEEDED"
    SYNTAX_PARSE_ERROR = "SYNTAX_PARSE_ERROR"


class SQLDefenseAuditReport(BaseModel):
    """Transparent per-layer security inspection receipt returned with every query."""

    layer1_readonly_enforced: bool = Field(
        default=True,
        description="True when DB connection ran under Read-Only role / SQLite authorizer.",
    )
    layer2_ast_verified: bool = Field(
        default=False,
        description="True when sqlglot AST validated single SELECT, table whitelist, and zero UNION/DML.",
    )
    layer3_tenant_rls_injected: bool = Field(
        default=False,
        description="True when tenant_id predicate was bound at both AST and DB RLS session levels.",
    )
    layer4_limit_and_timeout_applied: bool = Field(
        default=False,
        description="True when LIMIT <= max_rows and statement_timeout_ms were enforced.",
    )
    referenced_tables: list[str] = Field(
        default_factory=list,
        description="Physical database tables referenced by the query (excluding CTE aliases).",
    )
    effective_limit: int = Field(
        default=100,
        ge=1,
        le=100,
        description="Final row limit enforced on the rewritten SQL.",
    )
    statement_timeout_ms: int = Field(
        default=2000,
        ge=1,
        description="Hard execution timeout enforced in milliseconds.",
    )
    rejection_category: SQLRejectionCategory = Field(
        default=SQLRejectionCategory.NONE,
        description="Exact deterministic security rule that blocked a malicious or invalid query.",
    )
    rejection_reason: str | None = Field(
        default=None,
        description="Human-readable forensic explanation if blocked.",
    )


class AnalystQueryRequest(BaseModel):
    """Inbound natural-language (Arabic/English) financial analytics request."""

    tenant_id: str = Field(
        min_length=3,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
        description="Mandatory authenticated tenant identifier (e.g. TENANT_KSA_01).",
    )
    question: str = Field(
        min_length=3,
        max_length=1500,
        description="CFO or Operations natural-language question in Arabic or English.",
    )
    requester_role: str = Field(
        default="FINANCE_ADMIN",
        description="Authenticated caller role for audit logging.",
    )
    max_rows: int = Field(
        default=100,
        ge=1,
        le=100,
        description="Caller-requested row cap (strictly bounded to <= 100).",
    )
    statement_timeout_ms: int = Field(
        default=2000,
        ge=5,
        le=10000,
        description="Per-statement execution timeout in milliseconds.",
    )
    candidate_sql_override: str | None = Field(
        default=None,
        description=(
            "Optional raw SQL override used by automated Red-Team penetration tests to verify "
            "that even a completely compromised/jailbroken LLM cannot bypass the 4-layer SQL firewall."
        ),
    )


class AnalystQueryResponse(BaseModel):
    """Structured financial analytics result with exact SQL trace and 4-layer security proof."""

    tenant_id: str
    question: str
    verdict_status: SQLVerdictStatus
    generated_raw_sql: str = Field(
        default="",
        description="Initial SQL produced by the LLM / Text-to-SQL translator before AST hardening.",
    )
    executed_safe_sql: str = Field(
        default="",
        description="AST-verified, tenant-scoped, and LIMIT-capped SQL actually sent to the Read-Only DB.",
    )
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0
    currency: str = Field(default="SAR")
    executive_summary: str = Field(
        description="Grounded bilingual/executive summary synthesized strictly from returned rows.",
    )
    defense_audit: SQLDefenseAuditReport
    llm_provider_used: str = Field(
        default="DETERMINISTIC_SQL_COMPILER",
        description="Honest execution backend report: GEMINI_LIVE | OPENAI_LIVE | OLLAMA_LOCAL | SOVEREIGN_DETERMINISTIC_FALLBACK | DETERMINISTIC_SQL_COMPILER.",
    )
    llm_fallback_triggered: bool = Field(
        default=False,
        description="True when primary live LLM failed (e.g. HTTP 429 quota/timeout) and fell back cleanly.",
    )
    trace_id: str | None = None
    processing_ms: float = 0.0
