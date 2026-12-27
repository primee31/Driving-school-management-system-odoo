"""Generate ready-to-paste Supabase PostgreSQL SQL scripts from SQLAlchemy + Alembic.

Run from backend/:
    .venv\\Scripts\\python.exe -m scripts.generate_supabase_sql

Outputs under backend/supabase/:
    - 01_schema.sql         Complete PostgreSQL DDL compiled via Alembic (`upgrade head --sql`)
    - 02_rls_security.sql   Enables RLS & revokes direct anon/authenticated access on all tables
    - 05_seed_reference.sql Non-PII reference data only (roles, courses, mock_tests, questions, system_settings)
"""

from decimal import Decimal
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import Boolean, JSON

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.core.database import Base, SessionLocal
from app.models import Course, MockTest, Question, Role, SystemSetting  # noqa: F401
import app.models  # noqa: F401,F403 — ensure all 31 tables registered

SUPA_DIR = ROOT / "supabase"


def _sql_literal(val, col) -> str:
    if val is None:
        return "NULL"
    if isinstance(col.type, Boolean) or isinstance(val, bool):
        return "TRUE" if bool(val) else "FALSE"
    if isinstance(col.type, JSON):
        import json

        s = json.dumps(val, ensure_ascii=False).replace("'", "''")
        return f"'{s}'::json"
    if isinstance(val, (int, float, Decimal)):
        return str(val)
    s = str(val).replace("'", "''")
    return f"'{s}'"


def generate_schema_sql() -> int:
    env = os.environ.copy()
    env["DATABASE_URL"] = "postgresql+psycopg://postgres:placeholder@db.example.supabase.co:5432/postgres?sslmode=require"
    res = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head", "--sql"],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    hdr = (
        "-- ==========================================================================\n"
        "-- FirstGear Driving School — Complete Supabase PostgreSQL Schema (31 tables)\n"
        "-- Generated directly from Alembic migrations (offline PostgreSQL DDL).\n"
        "-- Run FIRST in Supabase SQL Editor on a fresh PostgreSQL database.\n"
        "-- ==========================================================================\n\n"
    )
    out = SUPA_DIR / "01_schema.sql"
    out.write_text(hdr + res.stdout.lstrip(), encoding="utf-8")
    return out.stat().st_size


def generate_rls_sql() -> int:
    tables = ["alembic_version"] + sorted(Base.metadata.tables.keys())
    lines = [
        "-- ==========================================================================",
        "-- FirstGear Driving School — Supabase Row Level Security (RLS) Hardening",
        "-- Enables RLS on all 31 application tables + alembic_version and revokes",
        "-- direct anon/authenticated PostgREST privileges.",
        "-- All application access is enforced by FastAPI (JWT + RBAC + IDOR checks).",
        "-- ==========================================================================",
        "",
        "BEGIN;",
    ]
    for t in tables:
        lines.append(f'ALTER TABLE public."{t}" ENABLE ROW LEVEL SECURITY;')
        lines.append(f'REVOKE ALL ON TABLE public."{t}" FROM anon, authenticated;')
    lines.extend(["", "COMMIT;", ""])
    out = SUPA_DIR / "02_rls_security.sql"
    out.write_text("\n".join(lines), encoding="utf-8")
    return len(tables)


def generate_reference_seed_sql() -> tuple[int, int]:
    lines = [
        "-- ==========================================================================",
        "-- FirstGear Driving School — Non-PII Reference Seed Data (PostgreSQL)",
        "-- Seeds ONLY non-sensitive reference data: roles, 4 courses, mock_tests,",
        "-- 16 Indian road-sign/traffic questions, and default system_settings.",
        "-- ZERO personal data, emails, phone numbers, or password hashes included.",
        "-- For accounts/demo data use scripts/seed.py or migrate_sqlite_to_postgres.py.",
        "-- ==========================================================================",
        "",
        "BEGIN;",
    ]
    total_rows = 0
    db = SessionLocal()
    try:
        for mdl in [Role, Course, MockTest, Question, SystemSetting]:
            tbl = mdl.__table__
            rows = db.execute(tbl.select()).mappings().all()
            cols = [c for c in tbl.columns if c.name != "updated_at"]
            lines.append(f"\n-- {tbl.name} ({len(rows)} rows)")
            for r in rows:
                cn = ", ".join(f'"{c.name}"' for c in cols)
                vs = ", ".join(_sql_literal(r[c.name], c) for c in cols)
                lines.append(f'INSERT INTO public."{tbl.name}" ({cn}) VALUES ({vs}) ON CONFLICT DO NOTHING;')
                total_rows += 1
            if "id" in tbl.c and rows:
                lines.append(
                    f"SELECT setval(pg_get_serial_sequence('public.{tbl.name}', 'id'), "
                    f"COALESCE((SELECT MAX(id) FROM public.{tbl.name}), 1), true);"
                )
    finally:
        db.close()

    lines.extend(["", "COMMIT;", ""])
    out = SUPA_DIR / "05_seed_reference.sql"
    out.write_text("\n".join(lines), encoding="utf-8")
    return total_rows, out.stat().st_size


def main() -> None:
    SUPA_DIR.mkdir(parents=True, exist_ok=True)
    sz = generate_schema_sql()
    tcnt = generate_rls_sql()
    rcnt, rsz = generate_reference_seed_sql()
    print(f"Generated 01_schema.sql ({sz} bytes)")
    print(f"Generated 02_rls_security.sql ({tcnt} tables protected with RLS)")
    print(f"Generated 05_seed_reference.sql ({rcnt} non-PII rows, {rsz} bytes)")


if __name__ == "__main__":
    main()
