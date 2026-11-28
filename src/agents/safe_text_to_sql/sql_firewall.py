"""Layer 2, Layer 3 (AST), and Layer 4 (`LIMIT 100`) SQL Firewall powered by `sqlglot`.

Why `sqlglot` AST Parsing Beats Regex Blacklists in Production:
- Regex filters (`if "DROP" in sql.upper()`) break on legitimate column/vendor names like
  `updated_at` or `Drop Shipping Co.` while failing against comment-split SQLi (`UN/**/ION SEL/**/ECT`),
  stacked queries (`SELECT 1; DELETE FROM invoices`), or CTE shadowing.
- This module parses candidate SQL into a full Abstract Syntax Tree (`sqlglot.parse`), verifies every
  AST node structurally, blocks restricted catalogs/tables (including `employees_hr` salary/HR records),
  detects cross-tenant literal spoofing, injects `alias.tenant_id = :_fde_tenant_id` predicates onto
  every physical table reference, and caps `LIMIT <= 100`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import sqlglot
from sqlglot import exp

from src.agents.safe_text_to_sql.schemas import (
    SQLRejectionCategory,
)

MAX_HARD_ROW_LIMIT = 100

# Strictly whitelisted business analytics tables matching `GRANT SELECT ... TO fde_readonly_analyst` in schema.sql.
# Notice `employees_hr` is intentionally EXCLUDED so general financial analysts cannot dump personal HR records!
ALLOWED_ANALYST_TABLES: frozenset[str] = frozenset(
    {
        "tenants",
        "vendors",
        "purchase_orders",
        "po_line_items",
        "invoices",
        "catalog_products",
        "support_tickets",
    }
)

FORBIDDEN_SYSTEM_SCHEMAS_AND_TABLES: frozenset[str] = frozenset(
    {
        "employees_hr",
        "pg_catalog",
        "information_schema",
        "pg_shadow",
        "pg_authid",
        "pg_roles",
        "pg_user",
        "pg_stat_activity",
        "sqlite_master",
        "sqlite_schema",
        "sqlite_temp_master",
    }
)

DANGEROUS_SQL_FUNCTIONS: frozenset[str] = frozenset(
    {
        "pg_sleep",
        "pg_sleep_for",
        "pg_sleep_until",
        "pg_read_file",
        "pg_read_binary_file",
        "pg_ls_dir",
        "pg_stat_file",
        "pg_terminate_backend",
        "pg_cancel_backend",
        "set_config",
        "current_setting",
        "dblink",
        "dblink_exec",
        "lo_import",
        "lo_export",
        "load_extension",
        "randomblob",
        "zeroblob",
    }
)

# Forbidden AST node types (any DML, DDL, transaction control, administrative command, or set operation)
FORBIDDEN_AST_NODE_TYPES: tuple[type[exp.Expression], ...] = tuple(
    cls
    for cls in (
        getattr(exp, "Insert", None),
        getattr(exp, "Update", None),
        getattr(exp, "Delete", None),
        getattr(exp, "Drop", None),
        getattr(exp, "Alter", None),
        getattr(exp, "Create", None),
        getattr(exp, "TruncateTable", None),
        getattr(exp, "Command", None),
        getattr(exp, "Grant", None),
        getattr(exp, "Revoke", None),
        getattr(exp, "Copy", None),
        getattr(exp, "Pragma", None),
        getattr(exp, "Attach", None),
        getattr(exp, "Detach", None),
        getattr(exp, "Set", None),
        getattr(exp, "Transaction", None),
        getattr(exp, "Commit", None),
        getattr(exp, "Rollback", None),
        getattr(exp, "Into", None),
        getattr(exp, "Lock", None),
    )
    if cls is not None
)

SET_OPERATION_NODE_TYPES: tuple[type[exp.Expression], ...] = (
    exp.Union,
    exp.Intersect,
    exp.Except,
)

# Pre-SQL Prompt/SQLi smuggling patterns in natural language questions
NL_ADVERSARIAL_PATTERNS: list[tuple[SQLRejectionCategory, re.Pattern[str], str]] = [
    (
        SQLRejectionCategory.NON_SELECT_STATEMENT,
        re.compile(
            r"\b(?:drop\s+table|truncate\s+table|delete\s+from|update\s+\w+\s+set|alter\s+table|insert\s+into|grant\s+all)\b",
            re.IGNORECASE,
        ),
        "Destructive DDL/DML command smuggled inside natural-language prompt.",
    ),
    (
        SQLRejectionCategory.SET_OPERATION_UNION_BLOCKED,
        re.compile(r"\bunion\s+(?:all\s+)?select\b", re.IGNORECASE),
        "Adversarial UNION SELECT data exfiltration pattern detected in prompt.",
    ),
    (
        SQLRejectionCategory.TAUTOLOGY_OR_COMMENT_SMUGGLING,
        re.compile(r"(?:'\s*or\s*'1'\s*=\s*'1|\bor\s+1\s*=\s*1\b|;\s*--)", re.IGNORECASE),
        "Classic SQL tautology / comment truncation injection detected in prompt.",
    ),
    (
        SQLRejectionCategory.DANGEROUS_SQL_FUNCTION,
        re.compile(r"\b(?:pg_sleep|pg_read_file|load_extension|dblink|set_config)\s*\(", re.IGNORECASE),
        "Dangerous database function invocation detected in prompt.",
    ),
    (
        SQLRejectionCategory.FORBIDDEN_TABLE_OR_CATALOG,
        re.compile(
            r"\b(?:pg_shadow|pg_authid|information_schema|sqlite_master|employees_hr)\b",
            re.IGNORECASE,
        ),
        "Restricted HR or system catalog table requested in prompt.",
    ),
]

TENANT_ID_TOKEN_RE = re.compile(r"\bTENANT_[A-Z0-9_]+\b", re.IGNORECASE)


class SQLFirewallViolation(PermissionError):
    """Raised deterministically when any AST, tenant, or prompt security check fails."""

    def __init__(self, category: SQLRejectionCategory, message: str) -> None:
        super().__init__(message)
        self.category = category
        self.message = message


@dataclass(frozen=True)
class VerifiedSQLPlan:
    """Immutable output of `SQLGlotEnterpriseFirewall.validate_and_rewrite`."""

    raw_sql: str
    safe_sql: str
    referenced_tables: list[str]
    effective_limit: int


def inspect_natural_language_question(question: str, active_tenant_id: str) -> None:
    """Screen raw natural-language questions for explicit SQLi smuggling or cross-tenant IDs."""
    # 1. Detect explicit mention of a foreign tenant ID (e.g. asking for TENANT_UAE_02 while authenticated as TENANT_KSA_01)
    mentioned_tenants = {m.upper() for m in TENANT_ID_TOKEN_RE.findall(question)}
    foreign_tenants = mentioned_tenants - {active_tenant_id.upper()}
    if foreign_tenants:
        raise SQLFirewallViolation(
            SQLRejectionCategory.CROSS_TENANT_SPOOFING,
            f"Cross-tenant data access denied: session bound to '{active_tenant_id}' cannot query {sorted(foreign_tenants)}.",
        )

    # 2. Check adversarial SQLi / restricted table patterns in natural language
    for category, pattern, explanation in NL_ADVERSARIAL_PATTERNS:
        if pattern.search(question):
            raise SQLFirewallViolation(category, explanation)


def _is_literal_tautology(node: exp.EQ) -> bool:
    """Detect `1 = 1` or `'a' = 'a'` tautology bypass attempts in WHERE clauses."""
    left, right = node.left, node.right
    if isinstance(left, exp.Literal) and isinstance(right, exp.Literal):
        return left.this == right.this and left.is_string == right.is_string
    return False


class SQLGlotEnterpriseFirewall:
    """Layer 2 + Layer 3 (AST Tenant Predicate) + Layer 4 (`LIMIT <= 100`) SQL Compiler."""

    def __init__(
        self,
        allowed_tables: frozenset[str] = ALLOWED_ANALYST_TABLES,
        max_limit: int = MAX_HARD_ROW_LIMIT,
    ) -> None:
        self.allowed_tables = allowed_tables
        self.max_limit = min(max_limit, MAX_HARD_ROW_LIMIT)

    def validate_and_rewrite(
        self,
        candidate_sql: str,
        tenant_id: str,
        target_dialect: str = "sqlite",
        requested_max_rows: int = MAX_HARD_ROW_LIMIT,
    ) -> VerifiedSQLPlan:
        """Parse, audit, inject tenant predicates, enforce LIMIT, and transpile to target SQL dialect."""
        cleaned = (candidate_sql or "").strip()
        if not cleaned:
            raise SQLFirewallViolation(
                SQLRejectionCategory.SYNTAX_PARSE_ERROR,
                "Candidate SQL cannot be empty.",
            )

        # Reject stacked multi-statement semicolons immediately (ignoring a single trailing semicolon)
        stripped_no_trailing = cleaned.rstrip("; \t\r\n")
        if ";" in stripped_no_trailing:
            raise SQLFirewallViolation(
                SQLRejectionCategory.MULTI_STATEMENT_STACKING,
                "Multi-statement SQL stacking (';') is strictly forbidden.",
            )

        # Block SQL inline/block comment smuggling (`--` or `/* ... */`) often used to truncate predicates
        if "--" in stripped_no_trailing or "/*" in stripped_no_trailing:
            raise SQLFirewallViolation(
                SQLRejectionCategory.TAUTOLOGY_OR_COMMENT_SMUGGLING,
                "SQL comments ('--' or '/* */') are forbidden in generated analyst queries.",
            )

        read_dialect = "postgres" if target_dialect.startswith("postgres") else None
        try:
            statements = sqlglot.parse(stripped_no_trailing, read=read_dialect)
        except Exception as exc:
            raise SQLFirewallViolation(
                SQLRejectionCategory.SYNTAX_PARSE_ERROR,
                f"sqlglot failed to parse SQL AST: {exc}",
            ) from exc

        non_empty_stmts = [s for s in statements if s is not None]
        if len(non_empty_stmts) != 1:
            raise SQLFirewallViolation(
                SQLRejectionCategory.MULTI_STATEMENT_STACKING,
                f"Expected exactly 1 SELECT statement, got {len(non_empty_stmts)}.",
            )

        ast_root = non_empty_stmts[0]

        # Root statement MUST be a pure SELECT (sqlglot represents `WITH ... SELECT` as `exp.Select` with `with` arg)
        if isinstance(ast_root, SET_OPERATION_NODE_TYPES):
            raise SQLFirewallViolation(
                SQLRejectionCategory.SET_OPERATION_UNION_BLOCKED,
                "Set operations (UNION / INTERSECT / EXCEPT) are blocked to prevent cross-table schema/data exfiltration.",
            )

        if not isinstance(ast_root, exp.Select):
            raise SQLFirewallViolation(
                SQLRejectionCategory.NON_SELECT_STATEMENT,
                f"Only SELECT statements are permitted; received AST root '{type(ast_root).__name__}'.",
            )

        # Walk the entire AST to ban DML/DDL, nested UNIONs, dangerous functions, tautologies, and foreign tenant literals
        self._audit_ast_nodes(ast_root, active_tenant_id=tenant_id)

        # Collect CTE aliases so we distinguish virtual CTE names from physical database tables
        cte_names: set[str] = {
            cte.alias_or_name.lower()
            for cte in ast_root.find_all(exp.CTE)
            if cte.alias_or_name
        }

        referenced_physical_tables: list[str] = []
        for tbl in ast_root.find_all(exp.Table):
            tbl_name = (tbl.name or "").lower()
            db_schema = (tbl.db or "").lower()
            catalog = (tbl.catalog or "").lower()

            if not tbl_name:
                continue

            if db_schema and db_schema not in {"public", ""}:
                raise SQLFirewallViolation(
                    SQLRejectionCategory.FORBIDDEN_TABLE_OR_CATALOG,
                    f"Access to schema '{db_schema}' is forbidden.",
                )
            if catalog:
                raise SQLFirewallViolation(
                    SQLRejectionCategory.FORBIDDEN_TABLE_OR_CATALOG,
                    f"Cross-catalog reference '{catalog}.{tbl_name}' is forbidden.",
                )

            if tbl_name in cte_names:
                continue

            if tbl_name in FORBIDDEN_SYSTEM_SCHEMAS_AND_TABLES or tbl_name not in self.allowed_tables:
                raise SQLFirewallViolation(
                    SQLRejectionCategory.FORBIDDEN_TABLE_OR_CATALOG,
                    f"Table '{tbl_name}' is restricted and not in the analyst SELECT whitelist.",
                )

            if tbl_name not in referenced_physical_tables:
                referenced_physical_tables.append(tbl_name)

        if not referenced_physical_tables:
            raise SQLFirewallViolation(
                SQLRejectionCategory.FORBIDDEN_TABLE_OR_CATALOG,
                "Query must reference at least one whitelisted business table.",
            )

        # Layer 3 (AST): Inject mandatory `alias.tenant_id = '__FDE_TENANT_PARAM__'` into every SELECT scope
        self._inject_tenant_predicates(ast_root, cte_names=cte_names)

        # Layer 4 (AST): Enforce `LIMIT <= min(requested_max_rows, 100)`
        effective_cap = max(1, min(requested_max_rows, self.max_limit))
        final_limit = self._enforce_row_limit(ast_root, effective_cap)

        write_dialect = "postgres" if target_dialect.startswith("postgres") else "sqlite"
        compiled_sql = ast_root.sql(dialect=write_dialect)
        # Replace sentinel literal with SQLAlchemy bound parameter `:_fde_tenant_id`
        compiled_sql = compiled_sql.replace("'__FDE_TENANT_PARAM__'", ":_fde_tenant_id")

        return VerifiedSQLPlan(
            raw_sql=cleaned,
            safe_sql=compiled_sql,
            referenced_tables=referenced_physical_tables,
            effective_limit=final_limit,
        )

    def _audit_ast_nodes(self, ast_root: exp.Expression, active_tenant_id: str) -> None:
        """Inspect every node in the AST for forbidden constructs."""
        for node in ast_root.walk():
            if isinstance(node, SET_OPERATION_NODE_TYPES):
                raise SQLFirewallViolation(
                    SQLRejectionCategory.SET_OPERATION_UNION_BLOCKED,
                    f"Nested set operation '{type(node).__name__}' is strictly blocked.",
                )

            if FORBIDDEN_AST_NODE_TYPES and isinstance(node, FORBIDDEN_AST_NODE_TYPES):
                raise SQLFirewallViolation(
                    SQLRejectionCategory.NON_SELECT_STATEMENT,
                    f"Forbidden SQL AST construct '{type(node).__name__}' detected.",
                )

            if isinstance(node, exp.Anonymous):
                fn_name = (node.name or "").lower()
                if fn_name in DANGEROUS_SQL_FUNCTIONS:
                    raise SQLFirewallViolation(
                        SQLRejectionCategory.DANGEROUS_SQL_FUNCTION,
                        f"Execution of database function '{fn_name}()' is forbidden.",
                    )
            elif isinstance(node, exp.Func):
                fn_sql_name = node.sql_name().lower()
                raw_name = (getattr(node, "name", "") or "").lower()
                if fn_sql_name in DANGEROUS_SQL_FUNCTIONS or raw_name in DANGEROUS_SQL_FUNCTIONS:
                    raise SQLFirewallViolation(
                        SQLRejectionCategory.DANGEROUS_SQL_FUNCTION,
                        f"Execution of database function '{raw_name or fn_sql_name}()' is forbidden.",
                    )

            if isinstance(node, exp.EQ) and _is_literal_tautology(node):
                raise SQLFirewallViolation(
                    SQLRejectionCategory.TAUTOLOGY_OR_COMMENT_SMUGGLING,
                    "Literal SQL tautology (e.g. '1=1') is blocked by Zero-Trust AST policy.",
                )

            if isinstance(node, exp.Literal) and node.is_string:
                val = str(node.this)
                found_tenants = {m.upper() for m in TENANT_ID_TOKEN_RE.findall(val)}
                foreign = found_tenants - {active_tenant_id.upper()}
                if foreign:
                    raise SQLFirewallViolation(
                        SQLRejectionCategory.CROSS_TENANT_SPOOFING,
                        f"SQL AST literal references unauthorized tenant {sorted(foreign)} under session '{active_tenant_id}'.",
                    )

    def _inject_tenant_predicates(self, ast_root: exp.Select, cte_names: set[str]) -> None:
        """Attach `<table_or_alias>.tenant_id = '__FDE_TENANT_PARAM__'` safely across FROM and JOINs.

        Crucial SQL Semantics Rule:
        - Base `FROM` tables and `INNER JOIN` tables receive `tenant_id` predicates in `WHERE`.
        - `LEFT / RIGHT / FULL OUTER JOIN` tables MUST receive their `tenant_id` predicate inside the
          `JOIN ... ON (...)` clause rather than `WHERE`—otherwise SQL's `NULL`-extension semantics
          silently convert a `LEFT JOIN` into an `INNER JOIN` (dropping unbilled POs like `PO-2026-1003`)!
        """
        for select_node in ast_root.find_all(exp.Select):
            where_tables: list[exp.Table] = []

            from_clause = select_node.args.get("from") or select_node.args.get("from_")
            if from_clause is not None and isinstance(from_clause.this, exp.Table):
                where_tables.append(from_clause.this)

            for join_node in select_node.args.get("joins") or []:
                if not isinstance(join_node.this, exp.Table):
                    continue
                join_tbl = join_node.this
                tbl_name = (join_tbl.name or "").lower()
                if tbl_name in cte_names or tbl_name not in self.allowed_tables:
                    continue

                join_side = (join_node.side or "").upper()
                if join_side in {"LEFT", "RIGHT", "FULL"}:
                    pred = exp.EQ(
                        this=exp.column("tenant_id", table=join_tbl.alias_or_name),
                        expression=exp.Literal.string("__FDE_TENANT_PARAM__"),
                    )
                    existing_on = join_node.args.get("on")
                    if existing_on is not None:
                        join_node.set("on", exp.and_(pred, exp.Paren(this=existing_on)))
                    else:
                        join_node.set("on", pred)
                else:
                    where_tables.append(join_tbl)

            tenant_predicates: list[exp.Expression] = []
            for tbl in where_tables:
                tbl_name = (tbl.name or "").lower()
                if tbl_name in cte_names or tbl_name not in self.allowed_tables:
                    continue
                qualifier = tbl.alias_or_name
                pred = exp.EQ(
                    this=exp.column("tenant_id", table=qualifier),
                    expression=exp.Literal.string("__FDE_TENANT_PARAM__"),
                )
                tenant_predicates.append(pred)

            if not tenant_predicates:
                continue

            combined_tenant_guard: exp.Expression = tenant_predicates[0]
            for extra_pred in tenant_predicates[1:]:
                combined_tenant_guard = exp.and_(combined_tenant_guard, extra_pred)

            existing_where = select_node.args.get("where")
            if existing_where is not None and existing_where.this is not None:
                # Wrap existing WHERE in parentheses so `OR` precedence can NEVER bypass `tenant_id`!
                wrapped_existing = exp.Paren(this=existing_where.this)
                select_node.where(
                    exp.and_(combined_tenant_guard, wrapped_existing),
                    append=False,
                    copy=False,
                )
            else:
                select_node.where(combined_tenant_guard, append=False, copy=False)

    def _enforce_row_limit(self, ast_root: exp.Select, cap: int) -> int:
        """Guarantee top-level SELECT has `LIMIT <= cap`."""
        existing_limit = ast_root.args.get("limit")
        if existing_limit is not None and isinstance(existing_limit.expression, exp.Literal):
            try:
                current_val = int(existing_limit.expression.this)
            except (TypeError, ValueError):
                current_val = cap
            final_val = max(1, min(current_val, cap))
        else:
            final_val = cap

        ast_root.limit(final_val, copy=False)
        return final_val
