"""Idempotent Phase 1.1 script to provision least-privilege Neon role `monsoonverse_app`.

Never prints passwords, tokens, or connection URLs.
Reads admin connection via DATABASE_ADMIN_URL / DATABASE_URL.
Reads password via MONSOONVERSE_APP_DB_PASSWORD or generates a local secret
only when `--write-local-env` is explicitly passed and `.env` lacks DATABASE_APP_URL.
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
from pathlib import Path
from urllib.parse import quote, urlparse, urlunparse

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def _load_env() -> dict[str, str]:
    env_path = ROOT_DIR / ".env"
    values: dict[str, str] = {}
    if env_path.is_file():
        from dotenv import dotenv_values

        raw = dotenv_values(env_path)
        values = {k: str(v) for k, v in raw.items() if v is not None}
    return values


def _build_role_url(admin_url: str, username: str, password: str) -> str:
    parsed = urlparse(admin_url)
    host = parsed.hostname or "localhost"
    port_part = f":{parsed.port}" if parsed.port else ""
    netloc = f"{quote(username, safe='')}:{quote(password, safe='')}@{host}{port_part}"
    return urlunparse((parsed.scheme, netloc, parsed.path, parsed.params, parsed.query, parsed.fragment))


def provision(*, write_local_env: bool = False) -> dict[str, object]:
    import psycopg
    from psycopg import sql as psql
    from psycopg.rows import dict_row

    file_env = _load_env()
    admin_url = (
        os.environ.get("DATABASE_ADMIN_URL")
        or os.environ.get("NEON_ADMIN_DATABASE_URL")
        or os.environ.get("DATABASE_URL")
        or file_env.get("DATABASE_ADMIN_URL")
        or file_env.get("DATABASE_URL")
    )
    if not admin_url:
        raise RuntimeError("No DATABASE_ADMIN_URL or DATABASE_URL found.")

    migration_sql = (
        ROOT_DIR / "db" / "migrations" / "002_phase1_1_app_role_grants.sql"
    ).read_text(encoding="utf-8")

    # Determine password strictly in-memory; never log or print
    existing_app_url = os.environ.get("DATABASE_APP_URL") or file_env.get("DATABASE_APP_URL")
    supplied_pw = os.environ.get("MONSOONVERSE_APP_DB_PASSWORD", "").strip()
    pw_to_set: str | None = None
    app_url = existing_app_url

    if supplied_pw:
        pw_to_set = supplied_pw
        app_url = _build_role_url(admin_url, "monsoonverse_app", supplied_pw)
    elif write_local_env and not existing_app_url:
        pw_to_set = secrets.token_urlsafe(28)
        app_url = _build_role_url(admin_url, "monsoonverse_app", pw_to_set)

    with psycopg.connect(admin_url, connect_timeout=15, row_factory=dict_row) as admin_conn:
        # Execute role + grants + RLS policies cleanly via PL/pgSQL + SQL statements
        with admin_conn.cursor() as cur:
            cur.execute(migration_sql)
            if pw_to_set is not None:
                cur.execute(
                    psql.SQL("ALTER ROLE monsoonverse_app WITH LOGIN PASSWORD {}").format(
                        psql.Literal(pw_to_set)
                    )
                )
        admin_conn.commit()

        with admin_conn.cursor() as cur:
            cur.execute(
                "SELECT rolname, rolsuper, rolbypassrls, rolcreaterole, rolcreatedb, rolcanlogin "
                "FROM pg_roles WHERE rolname = %s",
                ("monsoonverse_app",),
            )
            role_info = cur.fetchone()
            cur.execute(
                "SELECT table_name, privilege_type FROM information_schema.role_table_grants "
                "WHERE grantee = %s AND table_schema = 'public' ORDER BY table_name, privilege_type",
                ("monsoonverse_app",),
            )
            grants = cur.fetchall()

    # Persist DATABASE_APP_URL cleanly to gitignored .env only when explicitly requested
    env_updated = False
    if write_local_env and app_url and not existing_app_url:
        env_path = ROOT_DIR / ".env"
        current_text = env_path.read_text(encoding="utf-8") if env_path.is_file() else ""
        if current_text and not current_text.endswith("\n"):
            current_text += "\n"
        current_text += f"DATABASE_APP_URL={app_url}\n"
        env_path.write_text(current_text, encoding="utf-8")
        env_updated = True

    app_login_verified = False
    verified_user = None
    if app_url:
        with psycopg.connect(app_url, connect_timeout=15, row_factory=dict_row, prepare_threshold=None) as app_conn:
            with app_conn.cursor() as cur:
                cur.execute("SELECT current_user AS u, COUNT(*) AS visible_public_runs FROM simulation_runs")
                row = cur.fetchone()
                app_login_verified = bool(row and row["u"] == "monsoonverse_app")
                verified_user = row["u"] if row else None

    return {
        "migration_applied": "002_phase1_1_app_role_grants.sql",
        "role_info": role_info,
        "grants": grants,
        "env_updated_with_app_url": env_updated,
        "app_login_verified": app_login_verified,
        "verified_runtime_user": verified_user,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-local-env", action="store_true")
    args = parser.parse_args()
    print(json.dumps(provision(write_local_env=args.write_local_env), indent=2, default=str))
