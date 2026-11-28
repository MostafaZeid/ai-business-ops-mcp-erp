"""Layer 1 (Read-Only DB Role / Authorizer), Layer 3 (Postgres RLS), and Layer 4 (`statement_timeout`) Executor.

Provides defense-in-depth at the database driver/engine boundary so that EVEN IF a caller bypassed
Layer 2 (`sqlglot` AST) entirely and sent raw SQL directly to the executor:
1. On PostgreSQL 16:
   - `SET LOCAL ROLE fde_readonly_analyst` restricts permissions to `SELECT` on approved business tables.
   - `SELECT set_config('app.current_tenant_id', :tid, true)` activates Row-Level Security (RLS) policies.
   - `SET LOCAL statement_timeout = '<ms>'` kills runaway Cartesian joins in the Postgres kernel.
2. On Local SQLite Sandbox (`erp_sandbox.db`):
   - `PRAGMA query_only = ON` puts the connection into read-only mode.
   - `sqlite3.Connection.set_authorizer(...)` enforces a kernel-level C-callback whitelist allowing ONLY
     `SQLITE_SELECT`, `SQLITE_READ` on `ALLOWED_ANALYST_TABLES`, and safe aggregate/scalar `SQLITE_FUNCTION`s
     (blocking `employees_hr`, `sqlite_master`, `PRAGMA`, `INSERT/UPDATE/DELETE/DROP`, and `ATTACH`).
   - A `threading.Timer` watchdog invokes `raw_sqlite_conn.interrupt()` if execution exceeds `statement_timeout_ms`.
"""

from __future__ import annotations

import sqlite3
import threading
from dataclasses import dataclass
from typing import Any

from sqlalchemy import Engine, text
from sqlalchemy.exc import OperationalError, ProgrammingError

from src.agents.safe_text_to_sql.schemas import (
    SQLRejectionCategory,
)
from src.agents.safe_text_to_sql.sql_firewall import (
    ALLOWED_ANALYST_TABLES,
    DANGEROUS_SQL_FUNCTIONS,
    SQLFirewallViolation,
)
from src.core.db.connection import get_engine

_SQLITE_ALLOWED_ACTION_CODES: frozenset[int] = frozenset(
    {
        sqlite3.SQLITE_SELECT,
        sqlite3.SQLITE_READ,
        sqlite3.SQLITE_FUNCTION,
    }
)


@dataclass(frozen=True)
class ReadOnlyExecutionResult:
    columns: list[str]
    rows: list[dict[str, Any]]


_SQLITE_RECURSIVE_ACTION = getattr(sqlite3, "SQLITE_RECURSIVE", 33)


def _make_sqlite_zero_trust_authorizer(allowed_tables: frozenset[str]):
    """Build a strict C-level SQLite authorizer equivalent to `ROLE fde_readonly_analyst`."""

    def _authorizer(
        action_code: int,
        arg1: str | None,
        arg2: str | None,
        db_name: str | None,
        trigger_name: str | None,
    ) -> int:
        if action_code in {sqlite3.SQLITE_SELECT, _SQLITE_RECURSIVE_ACTION}:
            return sqlite3.SQLITE_OK

        if action_code == sqlite3.SQLITE_READ:
            table_name = (arg1 or "").lower()
            # Deny reading restricted HR tables (`employees_hr`) or SQLite system catalogs (`sqlite_master`)
            if table_name not in allowed_tables:
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        if action_code == sqlite3.SQLITE_FUNCTION:
            fn_name = (arg2 or "").lower()
            if fn_name in DANGEROUS_SQL_FUNCTIONS:
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        # Every other action (INSERT, UPDATE, DELETE, DROP_TABLE, PRAGMA, ATTACH, ALTER_TABLE, CREATE_*) -> DENY!
        return sqlite3.SQLITE_DENY

    return _authorizer


class ZeroTrustReadOnlyExecutor:
    """Executes verified SQL under strict Read-Only credentials, RLS context, and millisecond timeouts."""

    def __init__(
        self,
        engine: Engine | None = None,
        allowed_tables: frozenset[str] = ALLOWED_ANALYST_TABLES,
    ) -> None:
        self.engine = engine or get_engine()
        self.allowed_tables = allowed_tables

    @property
    def dialect_name(self) -> str:
        return self.engine.dialect.name

    def execute_readonly(
        self,
        sql: str,
        tenant_id: str,
        params: dict[str, Any] | None = None,
        statement_timeout_ms: int = 2000,
    ) -> ReadOnlyExecutionResult:
        if not tenant_id or not tenant_id.strip():
            raise ValueError("Mandatory tenant_id cannot be empty.")

        bound_params = dict(params or {})
        bound_params["_fde_tenant_id"] = tenant_id

        if self.dialect_name == "sqlite":
            return self._execute_sqlite_sandboxed(
                sql=sql,
                bound_params=bound_params,
                statement_timeout_ms=statement_timeout_ms,
            )
        return self._execute_postgres_rls_readonly(
            sql=sql,
            tenant_id=tenant_id,
            bound_params=bound_params,
            statement_timeout_ms=statement_timeout_ms,
        )

    def _execute_postgres_rls_readonly(
        self,
        sql: str,
        tenant_id: str,
        bound_params: dict[str, Any],
        statement_timeout_ms: int,
    ) -> ReadOnlyExecutionResult:
        timeout_int = max(5, int(statement_timeout_ms))
        try:
            with self.engine.connect() as conn:
                with conn.begin():
                    # Layer 4: Kernel-enforced statement timeout
                    conn.execute(text(f"SET LOCAL statement_timeout = '{timeout_int}ms'"))
                    # Layer 3: Bind tenant context for PostgreSQL Row-Level Security (RLS) policies
                    conn.execute(
                        text("SELECT set_config('app.current_tenant_id', :tid, true)"),
                        {"tid": tenant_id},
                    )
                    # Layer 1: Drop privileges to NOLOGIN read-only analyst role
                    conn.execute(text("SET LOCAL ROLE fde_readonly_analyst"))

                    cursor_res = conn.execute(text(sql), bound_params)
                    columns = list(cursor_res.keys())
                    rows = [dict(r._mapping) for r in cursor_res.fetchall()]
                    # Always rollback read-only transaction cleanly
                    conn.rollback()
                    return ReadOnlyExecutionResult(columns=columns, rows=rows)
        except (OperationalError, ProgrammingError) as exc:
            msg = str(exc)
            if "statement timeout" in msg.lower() or "canceling statement" in msg.lower():
                raise SQLFirewallViolation(
                    SQLRejectionCategory.STATEMENT_TIMEOUT_EXCEEDED,
                    f"PostgreSQL terminated query exceeding statement_timeout={timeout_int}ms.",
                ) from exc
            raise SQLFirewallViolation(
                SQLRejectionCategory.DB_READONLY_AUTHORIZER_BLOCK,
                f"PostgreSQL Read-Only / RLS engine rejected query: {msg}",
            ) from exc

    def _execute_sqlite_sandboxed(
        self,
        sql: str,
        bound_params: dict[str, Any],
        statement_timeout_ms: int,
    ) -> ReadOnlyExecutionResult:
        timeout_sec = max(0.005, float(statement_timeout_ms) / 1000.0)
        timed_out_flag = threading.Event()

        with self.engine.connect() as sa_conn:
            driver_conn: sqlite3.Connection = sa_conn.connection.dbapi_connection  # type: ignore[assignment]

            # Enable query_only BEFORE installing the strict authorizer (since PRAGMA itself is blocked afterward)
            driver_conn.execute("PRAGMA query_only = ON")
            driver_conn.set_authorizer(_make_sqlite_zero_trust_authorizer(self.allowed_tables))

            def _interrupt_on_timeout() -> None:
                timed_out_flag.set()
                driver_conn.interrupt()

            watchdog = threading.Timer(timeout_sec, _interrupt_on_timeout)
            watchdog.daemon = True
            watchdog.start()
            try:
                cursor_res = sa_conn.execute(text(sql), bound_params)
                columns = list(cursor_res.keys())
                rows = [dict(r._mapping) for r in cursor_res.fetchall()]
                return ReadOnlyExecutionResult(columns=columns, rows=rows)
            except Exception as exc:
                msg = str(exc)
                if timed_out_flag.is_set() or "interrupted" in msg.lower():
                    raise SQLFirewallViolation(
                        SQLRejectionCategory.STATEMENT_TIMEOUT_EXCEEDED,
                        f"Query interrupted after exceeding statement_timeout_ms={statement_timeout_ms}ms.",
                    ) from exc
                if "not authorized" in msg.lower() or "attempt to write a readonly database" in msg.lower():
                    raise SQLFirewallViolation(
                        SQLRejectionCategory.DB_READONLY_AUTHORIZER_BLOCK,
                        f"Layer-1 Read-Only DB Authorizer denied operation: {msg}",
                    ) from exc
                raise SQLFirewallViolation(
                    SQLRejectionCategory.DB_READONLY_AUTHORIZER_BLOCK,
                    f"Database execution error under read-only sandbox: {msg}",
                ) from exc
            finally:
                watchdog.cancel()
                driver_conn.set_authorizer(None)
                try:
                    driver_conn.execute("PRAGMA query_only = OFF")
                except Exception:
                    pass
