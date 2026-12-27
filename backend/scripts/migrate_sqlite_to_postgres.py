"""Safe data migration utility: SQLite (firstgear.db) -> Supabase PostgreSQL.

Usage (from backend/):
    1. Backup SQLite first (the script NEVER modifies or deletes SQLite!).
    2. Set target Supabase URL:
         $env:TARGET_DATABASE_URL="postgresql+psycopg://postgres:<PASS>@db.<REF>.supabase.co:5432/postgres?sslmode=require"
    3. Run Alembic migrations on Supabase FIRST:
         $env:DATABASE_URL=$env:TARGET_DATABASE_URL
         .venv\\Scripts\\python.exe -m alembic upgrade head
    4. Execute data copy + row-count & sequence verification:
         .venv\\Scripts\\python.exe -m scripts.migrate_sqlite_to_postgres
"""

import os
import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.core.database import Base
from app.models import *  # noqa: F401,F403 — load all 31 ORM tables


def _normalize_pg_url(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith("postgres://"):
        raw = "postgresql+psycopg://" + raw[len("postgres://") :]
    elif raw.startswith("postgresql://") and "+psycopg" not in raw:
        raw = "postgresql+psycopg://" + raw[len("postgresql://") :]
    return raw


def migrate(source_url: str, target_url: str, dry_run: bool = False) -> None:
    target_url = _normalize_pg_url(target_url)
    if not target_url.startswith("postgresql"):
        raise ValueError("TARGET_DATABASE_URL must be a PostgreSQL / Supabase connection URL.")

    src_engine = create_engine(source_url, future=True)
    dst_args = {"prepare_threshold": None} if ("pooler.supabase.com" in target_url or ":6543/" in target_url) else {}
    dst_engine = create_engine(target_url, connect_args=dst_args, future=True)

    # Respect FK dependency order from SQLAlchemy metadata
    ordered_tables = list(Base.metadata.sorted_tables)
    src_tables = set(inspect(src_engine).get_table_names())
    dst_tables = set(inspect(dst_engine).get_table_names())

    missing_dst = [t.name for t in ordered_tables if t.name not in dst_tables]
    if missing_dst:
        raise RuntimeError(
            f"Target DB is missing tables: {missing_dst}. Run 'alembic upgrade head' on Supabase first!"
        )

    print(f"Source: {source_url}")
    print(f"Target: {target_url.split('@')[-1]}")
    print(f"Dry run: {dry_run}\n")

    with src_engine.connect() as src_conn, dst_engine.begin() as dst_conn:
        # Abort cleanly if target already has user data (prevents accidental overwrite)
        existing_users = dst_conn.execute(text("SELECT COUNT(*) FROM users")).scalar() or 0
        if existing_users > 0 and not dry_run:
            raise RuntimeError(
                f"Target DB already contains {existing_users} user(s). Aborting to avoid overwriting existing data."
            )

        summary = []
        for table in ordered_tables:
            if table.name not in src_tables:
                summary.append((table.name, 0, 0, "skipped (not in source)"))
                continue
            rows = src_conn.execute(table.select()).mappings().all()
            src_count = len(rows)
            if not dry_run and rows:
                dst_conn.execute(table.insert(), [dict(r) for r in rows])
            dst_count = src_count if dry_run else (dst_conn.execute(text(f'SELECT COUNT(*) FROM "{table.name}"')).scalar() or 0)
            status = "OK" if src_count == dst_count else "MISMATCH"
            summary.append((table.name, src_count, dst_count, status))

            # Reset PostgreSQL serial/identity sequence for tables with integer `id` PK
            if not dry_run and "id" in table.c and src_count > 0:
                seq_name = dst_conn.execute(
                    text("SELECT pg_get_serial_sequence(:tbl, 'id')"),
                    {"tbl": f'public."{table.name}"'},
                ).scalar()
                if seq_name:
                    dst_conn.execute(
                        text(
                            f"SELECT setval('{seq_name}', "
                            f"COALESCE((SELECT MAX(id) FROM public.\"{table.name}\"), 1), true)"
                        )
                    )

    print(f"{'Table':<26} {'Source':>8} {'Target':>8}  Status")
    print("-" * 56)
    mismatches = 0
    for name, sc, dc, st in summary:
        print(f"{name:<26} {sc:>8} {dc:>8}  {st}")
        if st == "MISMATCH":
            mismatches += 1
    if mismatches:
        raise RuntimeError(f"Migration finished with {mismatches} row-count mismatch(es)!")
    print("\nMigration completed & verified!" if not dry_run else "\nDry run passed (no data written).")


if __name__ == "__main__":
    src = os.getenv("SOURCE_DATABASE_URL", f"sqlite:///{(ROOT / 'firstgear.db').as_posix()}")
    tgt = os.getenv("TARGET_DATABASE_URL", "")
    dry = os.getenv("DRY_RUN", "false").lower() in ("1", "true", "yes")
    if not tgt:
        print("ERROR: Set TARGET_DATABASE_URL to your Supabase PostgreSQL URL before running.")
        sys.exit(1)
    migrate(src, tgt, dry_run=dry)
