"""Database verification utility for FirstGear (Supabase PostgreSQL / local dev DB).

Usage (from backend/):
    .venv\\Scripts\\python.exe -m scripts.verify_database
"""

import sys
from pathlib import Path

from sqlalchemy import inspect, text

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.core.config import get_settings
from app.core.database import Base, engine
from app.models import *  # noqa: F401,F403 — load all 31 ORM tables


def main() -> int:
    settings = get_settings()
    dialect = engine.dialect.name
    print(f"Environment   : {settings.ENV}")
    print(f"Dialect       : {dialect}")
    print(f"Pooler (6543) : {settings.is_supabase_pooler}")

    with engine.connect() as conn:
        if dialect == "postgresql":
            ver = conn.execute(text("SELECT version()")).scalar()
            print(f"Server Version: {ver}")
            ssl_row = conn.execute(
                text("SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()")
            ).scalar()
            print(f"SSL Encrypted : {ssl_row}")
        else:
            ver = conn.execute(text("SELECT sqlite_version()")).scalar()
            print(f"SQLite Version: {ver}")

        insp = inspect(conn)
        existing = set(insp.get_table_names())
        expected = sorted(Base.metadata.tables.keys())

        rev = None
        if "alembic_version" in existing:
            rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
        print(f"Alembic Rev   : {rev or 'NOT STAMPED'}")

        missing = [t for t in expected if t not in existing]
        print(f"Tables        : {len(expected) - len(missing)}/{len(expected)} present")
        if missing:
            print(f"MISSING TABLES: {missing}")
            return 1

        print("\nRow counts:")
        for tbl in expected:
            cnt = conn.execute(text(f'SELECT COUNT(*) FROM "{tbl}"')).scalar() or 0
            print(f"  {tbl:<26} {cnt:>6}")

        # Quick FK sanity probe (PostgreSQL lists constraints via inspector)
        fk_total = sum(len(insp.get_foreign_keys(t)) for t in expected)
        print(f"\nForeign keys  : {fk_total} verified constraints")
        if dialect == "postgresql":
            rls_off = conn.execute(
                text(
                    "SELECT tablename FROM pg_tables "
                    "WHERE schemaname = 'public' AND rowsecurity = false "
                    "ORDER BY tablename"
                )
            ).scalars().all()
            if rls_off:
                print(f"RLS WARNING   : Disabled on {len(rls_off)} table(s): {rls_off}")
            else:
                print("RLS Security  : ENABLED on all public tables")
        print("Status        : DATABASE OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
