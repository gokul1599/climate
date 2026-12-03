"""Optional Neon PostgreSQL persistence with centralized pool lifecycle & RLS context.

Dual-mode operation:
- When DATABASE_URL / NEON_DATABASE_URL is configured, manages a bounded psycopg_pool
  (sized conservatively when Neon `-pooler` PgBouncer URL is detected to avoid
  conflicting nested pooling, with prepared statements disabled on PgBouncer) and sets
  transaction-local RLS context (`app.current_user_id`, `app.rls_bypass`) safely.
- When unset (e.g., offline judge container with --network none), remains completely
  dormant with zero external network calls.
"""
from __future__ import annotations

import json
import os
import ssl
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import unquote, urlparse

_SCHEMA_READY = False
_ENV_LOADED = False
_POOL_LOCK = threading.Lock()
_POOL: Any = None
_POOL_URL: str | None = None


def _load_env_once() -> None:
    global _ENV_LOADED
    if _ENV_LOADED:
        return
    _ENV_LOADED = True
    env_path = Path(__file__).resolve().parents[1] / ".env"
    if not env_path.is_file():
        return
    try:
        from dotenv import load_dotenv

        load_dotenv(env_path, override=False)
    except ImportError:
        pass


def _is_production() -> bool:
    return (os.environ.get("MONSOONVERSE_ENV") or "development").strip().lower() == "production"


def get_app_database_url() -> str | None:
    """Resolve runtime application DB URL, refusing silent fallback to owner URL in production."""
    _load_env_once()
    app_url = os.environ.get("NEON_APP_DATABASE_URL") or os.environ.get("DATABASE_APP_URL")
    if app_url and app_url.strip():
        return app_url.strip()
    if _is_production():
        return None
    fallback = os.environ.get("NEON_DATABASE_URL") or os.environ.get("DATABASE_URL")
    return fallback.strip() if fallback and fallback.strip() else None


def get_admin_database_url() -> str | None:
    """Resolve administrative/migration DB URL separately from normal application runtime URL."""
    _load_env_once()
    url = (
        os.environ.get("DATABASE_ADMIN_URL")
        or os.environ.get("NEON_ADMIN_DATABASE_URL")
        or os.environ.get("NEON_DATABASE_URL")
        or os.environ.get("DATABASE_URL")
    )
    return url.strip() if url and url.strip() else None


def get_database_url() -> str | None:
    """Return runtime application DB URL for normal API connections."""
    return get_app_database_url()


def is_db_configured() -> bool:
    return get_app_database_url() is not None


def is_using_dedicated_app_role() -> bool:
    _load_env_once()
    return bool((os.environ.get("NEON_APP_DATABASE_URL") or os.environ.get("DATABASE_APP_URL") or "").strip())


def is_neon_pooler_url(url: str | None) -> bool:
    """Detect whether DATABASE_URL points at Neon's external PgBouncer `-pooler` endpoint."""
    if not url:
        return False
    host = (urlparse(url).hostname or "").lower()
    return "-pooler" in host or "pgbouncer=true" in url.lower()


def _pool_config(url: str) -> dict[str, Any]:
    neon_pooler = is_neon_pooler_url(url)
    default_min = 0 if neon_pooler else 1
    default_max = 4 if neon_pooler else 8
    try:
        min_size = max(0, int(os.environ.get("MONSOONVERSE_DB_POOL_MIN", str(default_min))))
    except ValueError:
        min_size = default_min
    try:
        max_size = max(max(1, min_size), int(os.environ.get("MONSOONVERSE_DB_POOL_MAX", str(default_max))))
    except ValueError:
        max_size = default_max
    try:
        timeout = max(1.0, float(os.environ.get("MONSOONVERSE_DB_POOL_TIMEOUT_S", "10.0")))
    except ValueError:
        timeout = 10.0
    return {
        "neon_pooler": neon_pooler,
        "min_size": min_size,
        "max_size": max_size,
        "timeout": timeout,
        "prepare_threshold": None if neon_pooler else 5,
    }


class _CompatConn:
    """Thin wrapper unifying pg8000.dbapi and psycopg connections with dict rows."""

    def __init__(self, conn: Any, driver: str, managed_by_pool: bool = False) -> None:
        self._conn = conn
        self._driver = driver
        self._managed_by_pool = managed_by_pool

    def __enter__(self) -> "_CompatConn":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        try:
            if exc_type is not None:
                self._conn.rollback()
        finally:
            if not self._managed_by_pool:
                self._conn.close()

    def apply_rls_context(
        self,
        *,
        user_id: str | None = None,
        bypass_rls: bool = False,
    ) -> None:
        """Apply transaction-local session identity without leaking across pooled uses."""
        cur = self._conn.cursor()
        try:
            cur.execute(
                "SELECT set_config('app.current_user_id', %s, true), set_config('app.rls_bypass', %s, true)",
                (user_id or "anonymous-local", "on" if bypass_rls else "off"),
            )
        finally:
            cur.close()

    def clear_rls_context(self) -> None:
        """Reset transaction-local/session context defensively before returning to pool."""
        try:
            self._conn.rollback()
        except Exception:
            pass
        try:
            cur = self._conn.cursor()
            cur.execute("SELECT set_config('app.current_user_id', '', true), set_config('app.rls_bypass', 'off', true)")
            cur.close()
            self._conn.rollback()
        except Exception:
            pass

    def execute_ddl(self, sql: str) -> None:
        cur = self._conn.cursor()
        try:
            if self._driver == "psycopg":
                cur.execute(sql)
            else:
                for stmt in [s.strip() for s in sql.split(";") if s.strip()]:
                    cur.execute(stmt)
            self._conn.commit()
        finally:
            cur.close()

    def fetch_one(self, sql: str, params: tuple = ()) -> dict[str, Any] | None:
        cur = self._conn.cursor()
        try:
            cur.execute(sql, params)
            row = cur.fetchone()
            if row is None:
                return None
            if isinstance(row, dict):
                return row
            cols = [d[0] for d in cur.description]
            return dict(zip(cols, row))
        finally:
            cur.close()

    def fetch_all(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        cur = self._conn.cursor()
        try:
            cur.execute(sql, params)
            rows = cur.fetchall()
            if not rows:
                return []
            if isinstance(rows[0], dict):
                return list(rows)
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, r)) for r in rows]
        finally:
            cur.close()

    def execute_write(self, sql: str, params: tuple = ()) -> int:
        cur = self._conn.cursor()
        try:
            cur.execute(sql, params)
            rc = cur.rowcount
            self._conn.commit()
            return rc
        finally:
            cur.close()


def _connect_pg8000(url: str) -> _CompatConn:
    import pg8000.dbapi

    parsed = urlparse(url)
    ssl_ctx = ssl.create_default_context()
    conn = pg8000.dbapi.connect(
        user=unquote(parsed.username or ""),
        password=unquote(parsed.password or ""),
        host=parsed.hostname or "localhost",
        port=parsed.port or 5432,
        database=parsed.path.lstrip("/") or "neondb",
        ssl_context=ssl_ctx,
        timeout=10,
    )
    return _CompatConn(conn, "pg8000")


def _connect() -> _CompatConn:
    """Open a single DB connection (kept compatible for direct unit tests)."""
    url = get_database_url()
    if not url:
        raise RuntimeError("Neon database URL is not configured")

    try:
        import psycopg
        from psycopg.rows import dict_row
    except ImportError:
        psycopg = None  # type: ignore[assignment]
        dict_row = None  # type: ignore[assignment]

    if psycopg is not None:
        cfg = _pool_config(url)
        conn = psycopg.connect(
            url,
            connect_timeout=int(cfg["timeout"]),
            row_factory=dict_row,
            prepare_threshold=cfg["prepare_threshold"],
        )
        return _CompatConn(conn, "psycopg")

    return _connect_pg8000(url)


def init_db_pool() -> Any | None:
    """Initialize centralized psycopg_pool if configured and available."""
    global _POOL, _POOL_URL
    url = get_database_url()
    if not url:
        return None
    with _POOL_LOCK:
        if _POOL is not None and _POOL_URL == url:
            return _POOL
        if _POOL is not None:
            try:
                _POOL.close()
            except Exception:
                pass
            _POOL = None
            _POOL_URL = None
        try:
            from psycopg.rows import dict_row
            from psycopg_pool import ConnectionPool
        except ImportError:
            return None

        cfg = _pool_config(url)
        pool = ConnectionPool(
            conninfo=url,
            min_size=cfg["min_size"],
            max_size=cfg["max_size"],
            timeout=cfg["timeout"],
            max_idle=60.0,
            max_lifetime=1800.0,
            kwargs={
                "connect_timeout": int(cfg["timeout"]),
                "row_factory": dict_row,
                "prepare_threshold": cfg["prepare_threshold"],
            },
            open=True,
        )
        _POOL = pool
        _POOL_URL = url
        return _POOL


def close_db_pool() -> None:
    """Shut down the centralized DB connection pool cleanly."""
    global _POOL, _POOL_URL, _SCHEMA_READY
    with _POOL_LOCK:
        if _POOL is not None:
            try:
                _POOL.close()
            finally:
                _POOL = None
                _POOL_URL = None
        _SCHEMA_READY = False


def get_pool_status() -> dict[str, Any]:
    url = get_database_url()
    if not url:
        return {"configured": False, "pooled": False, "neon_external_pooler": False}
    cfg = _pool_config(url)
    base: dict[str, Any] = {
        "configured": True,
        "pooled": _POOL is not None,
        "neon_external_pooler": cfg["neon_pooler"],
        "min_size": cfg["min_size"],
        "max_size": cfg["max_size"],
        "prepare_threshold": cfg["prepare_threshold"],
    }
    if _POOL is not None and hasattr(_POOL, "get_stats"):
        try:
            st = _POOL.get_stats()
            base["pool_size"] = st.get("pool_size")
            base["pool_available"] = st.get("pool_available")
            base["requests_waiting"] = st.get("requests_waiting")
        except Exception:
            pass
    return base


@contextmanager
def _acquire_connection(
    *,
    user_id: str | None = None,
    bypass_rls: bool = False,
    apply_rls: bool = True,
) -> Iterator[_CompatConn]:
    pool = init_db_pool()
    if pool is not None:
        with pool.connection() as raw_conn:
            wrapped = _CompatConn(raw_conn, "psycopg-pool", managed_by_pool=True)
            try:
                if apply_rls:
                    wrapped.apply_rls_context(user_id=user_id, bypass_rls=bypass_rls)
                yield wrapped
            finally:
                wrapped.clear_rls_context()
        return

    with _connect() as wrapped:
        if apply_rls:
            wrapped.apply_rls_context(user_id=user_id, bypass_rls=bypass_rls)
        yield wrapped


def ensure_schema() -> None:
    """Verify schema readiness without running DDL on least-privilege runtime role."""
    global _SCHEMA_READY
    if _SCHEMA_READY:
        return

    with _acquire_connection(apply_rls=False) as conn:
        try:
            reg = conn.fetch_one("SELECT to_regclass('public.simulation_runs') AS tbl")
        except Exception:
            reg = None
        if reg and reg.get("tbl"):
            _SCHEMA_READY = True
            return

        # Backwards compatibility for unit-test mocks using _connect()
        if not is_using_dedicated_app_role() and not _is_production():
            schema_sql = (Path(__file__).resolve().parents[1] / "db" / "schema.sql").read_text(encoding="utf-8")
            conn.execute_ddl(schema_sql)
            _SCHEMA_READY = True
            return

    # If runtime lacks table and admin URL exists outside production, run migration via admin connection
    admin_url = get_admin_database_url()
    if admin_url and not _is_production():
        schema_sql = (Path(__file__).resolve().parents[1] / "db" / "schema.sql").read_text(encoding="utf-8")
        try:
            import psycopg
            from psycopg.rows import dict_row

            with psycopg.connect(admin_url, connect_timeout=15, row_factory=dict_row, prepare_threshold=None) as admin_conn:
                _CompatConn(admin_conn, "psycopg").execute_ddl(schema_sql)
            _SCHEMA_READY = True
            return
        except Exception:
            pass

    raise RuntimeError(
        "Database schema not initialized. Apply db/schema.sql and migrations via admin connection before starting API."
    )


def run_admin_migrations(sql_paths: list[Path] | None = None) -> list[str]:
    """Execute DDL/migrations strictly over separate admin credentials."""
    admin_url = get_admin_database_url()
    if not admin_url:
        raise RuntimeError("Admin DATABASE_ADMIN_URL / DATABASE_URL not configured")
    import psycopg
    from psycopg.rows import dict_row

    paths = sql_paths or [Path(__file__).resolve().parents[1] / "db" / "schema.sql"]
    applied: list[str] = []
    with psycopg.connect(admin_url, connect_timeout=15, row_factory=dict_row, prepare_threshold=None) as admin_conn:
        compat = _CompatConn(admin_conn, "psycopg")
        for path in paths:
            compat.execute_ddl(path.read_text(encoding="utf-8"))
            applied.append(path.name)
    return applied


def verify_runtime_role_safety() -> dict[str, Any]:
    """Verify current app connection is not superuser, BYPASSRLS, or owner of simulation_runs."""
    with _acquire_connection(apply_rls=False) as conn:
        info = conn.fetch_one(
            "SELECT r.rolname AS role, r.rolsuper, r.rolbypassrls, "
            "(SELECT t.tableowner FROM pg_tables t WHERE t.schemaname = 'public' AND t.tablename = 'simulation_runs') AS table_owner "
            "FROM pg_roles r WHERE r.rolname = current_user"
        )
    if not info:
        return {"role": None, "rls_enforced_for_role": False}
    is_owner = info["role"] == info.get("table_owner")
    rls_safe = (not info["rolsuper"]) and (not info["rolbypassrls"]) and (not is_owner)
    return {
        "role": info["role"],
        "rolsuper": bool(info["rolsuper"]),
        "rolbypassrls": bool(info["rolbypassrls"]),
        "is_table_owner": bool(is_owner),
        "rls_enforced_for_role": bool(rls_safe),
    }


def get_db_status() -> dict[str, Any]:
    if not is_db_configured():
        mode = "blocked-missing-app-role" if _is_production() else "offline-disabled"
        return {"connected": False, "provider": "neon", "mode": mode, "pool": get_pool_status()}
    try:
        ensure_schema()
        role_safety = verify_runtime_role_safety()
        with _acquire_connection(user_id="anonymous-local", bypass_rls=False) as conn:
            row = conn.fetch_one(
                "SELECT COUNT(*) AS run_count, MAX(created_at) AS last_run_at, current_database() AS db FROM simulation_runs"
            )
        last_at = row["last_run_at"].isoformat() if row and row.get("last_run_at") else None
        return {
            "connected": True,
            "provider": "neon",
            "mode": "live",
            "database": row["db"] if row else "neondb",
            "run_count": int(row["run_count"]) if row else 0,
            "last_run_at": last_at,
            "runtime_role": role_safety,
            "dedicated_app_role_configured": is_using_dedicated_app_role(),
            "pool": get_pool_status(),
        }
    except Exception as exc:
        return {
            "connected": False,
            "provider": "neon",
            "mode": "error",
            "detail": f"Database check failed ({type(exc).__name__})",
            "pool": get_pool_status(),
        }


_SELECT_COLS = """
    id, created_at,
    COALESCE(NULLIF(name, ''), window_label || ' — ' || scenario) AS name,
    scenario, window_id, window_label, doy_sincos, steps, inference_ms,
    COALESCE(model_version, 'MonsoonVerse-LocalResNet-v4') AS model_version,
    COALESCE(configuration, '{}'::jsonb) AS configuration,
    regional_summary, anomalies,
    COALESCE(notes, '') AS notes,
    COALESCE(owner_id, 'legacy-public') AS owner_id,
    COALESCE(visibility, 'public') AS visibility
"""


def insert_simulation_run(
    scenario: str,
    window_id: int,
    window_label: str,
    doy_sincos: list[float],
    steps: int,
    inference_ms: float,
    regional_summary: list[dict[str, Any]],
    anomalies: list[dict[str, Any]] | None = None,
    name: str | None = None,
    model_version: str = "MonsoonVerse-LocalResNet-v4",
    configuration: dict[str, Any] | None = None,
    notes: str = "",
    owner_id: str = "anonymous-local",
    visibility: str = "private",
) -> dict[str, Any]:
    ensure_schema()
    display_name = (name or "").strip() or f"{window_label} ({scenario})"
    sql = f"""
        INSERT INTO simulation_runs (
            name, scenario, window_id, window_label, doy_sincos, steps,
            inference_ms, model_version, configuration, regional_summary, anomalies, notes,
            owner_id, visibility
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb, %s, %s, %s)
        RETURNING {_SELECT_COLS}
    """
    with _acquire_connection(user_id=owner_id, bypass_rls=False) as conn:
        row = conn.fetch_one(
            sql,
            (
                display_name,
                scenario,
                int(window_id),
                window_label,
                [float(x) for x in doy_sincos],
                int(steps),
                float(inference_ms),
                model_version,
                json.dumps(configuration or {}),
                json.dumps(regional_summary),
                json.dumps(anomalies) if anomalies is not None else None,
                notes or "",
                owner_id,
                visibility,
            ),
        )
        conn._conn.commit()
    return _serialise_row(row or {})


def list_simulation_runs(
    limit: int = 20,
    offset: int = 0,
    search: str | None = None,
    scenario: str | None = None,
    owner_id: str | None = None,
    is_admin: bool = False,
) -> tuple[list[dict[str, Any]], int]:
    if not is_db_configured():
        return [], 0
    ensure_schema()
    clauses: list[str] = []
    params: list[Any] = []

    if not is_admin:
        if owner_id:
            clauses.append("(visibility = 'public' OR owner_id = %s)")
            params.append(owner_id)
        else:
            clauses.append("visibility = 'public'")

    if scenario and scenario != "all":
        clauses.append("scenario = %s")
        params.append(scenario)
    if search and search.strip():
        q = f"%{search.strip()}%"
        clauses.append("(COALESCE(name, '') ILIKE %s OR window_label ILIKE %s OR scenario ILIKE %s)")
        params.extend([q, q, q])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    lim = max(1, min(int(limit), 100))
    off = max(0, int(offset))

    count_sql = f"SELECT COUNT(*) AS total FROM simulation_runs {where_sql}"
    list_sql = f"""
        SELECT {_SELECT_COLS}
        FROM simulation_runs
        {where_sql}
        ORDER BY created_at DESC, id DESC
        LIMIT %s OFFSET %s
    """
    with _acquire_connection(user_id=owner_id or "anonymous-local", bypass_rls=is_admin) as conn:
        cnt_row = conn.fetch_one(count_sql, tuple(params))
        rows = conn.fetch_all(list_sql, tuple(params + [lim, off]))
    return [_serialise_row(r) for r in rows], int(cnt_row["total"]) if cnt_row else 0


def get_simulation_run(
    run_id: int,
    *,
    owner_id: str | None = None,
    is_admin: bool = False,
) -> dict[str, Any] | None:
    if not is_db_configured():
        return None
    ensure_schema()
    sql = f"SELECT {_SELECT_COLS} FROM simulation_runs WHERE id = %s"
    with _acquire_connection(user_id=owner_id or "anonymous-local", bypass_rls=is_admin) as conn:
        row = conn.fetch_one(sql, (int(run_id),))
    if not row:
        return None
    rec = _serialise_row(row)
    if not is_admin and rec.get("visibility") != "public" and rec.get("owner_id") != owner_id:
        return None
    return rec


def update_simulation_run(
    run_id: int,
    name: str | None = None,
    notes: str | None = None,
    *,
    owner_id: str | None = None,
    is_admin: bool = False,
) -> dict[str, Any] | None:
    if not is_db_configured():
        return None
    ensure_schema()
    sets: list[str] = []
    params: list[Any] = []
    if name is not None:
        sets.append("name = %s")
        params.append(name.strip())
    if notes is not None:
        sets.append("notes = %s")
        params.append(notes)
    if not sets:
        return get_simulation_run(run_id, owner_id=owner_id, is_admin=is_admin)
    where_clause = "id = %s"
    params.append(int(run_id))
    if not is_admin and owner_id is not None:
        where_clause += " AND owner_id = %s"
        params.append(owner_id)
    sql = f"""
        UPDATE simulation_runs
        SET {', '.join(sets)}
        WHERE {where_clause}
        RETURNING {_SELECT_COLS}
    """
    with _acquire_connection(user_id=owner_id or "anonymous-local", bypass_rls=is_admin) as conn:
        row = conn.fetch_one(sql, tuple(params))
        conn._conn.commit()
    return _serialise_row(row) if row else None


def delete_simulation_run(
    run_id: int,
    *,
    owner_id: str | None = None,
    is_admin: bool = False,
) -> bool:
    if not is_db_configured():
        return False
    ensure_schema()
    where_clause = "id = %s"
    params: list[Any] = [int(run_id)]
    if not is_admin and owner_id is not None:
        where_clause += " AND owner_id = %s"
        params.append(owner_id)
    with _acquire_connection(user_id=owner_id or "anonymous-local", bypass_rls=is_admin) as conn:
        rc = conn.execute_write(f"DELETE FROM simulation_runs WHERE {where_clause}", tuple(params))
    return rc > 0


def _serialise_row(row: dict[str, Any]) -> dict[str, Any]:
    out = dict(row)
    if out.get("created_at") is not None and hasattr(out["created_at"], "isoformat"):
        out["created_at"] = out["created_at"].isoformat()
    for jf in ("regional_summary", "anomalies", "configuration"):
        if isinstance(out.get(jf), str):
            out[jf] = json.loads(out[jf])
    return out
