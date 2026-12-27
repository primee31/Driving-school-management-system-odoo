# Supabase Managed PostgreSQL Setup & Migration Guide — FirstGear

FirstGear runs **natively** with zero container runtime required and uses **Supabase Managed PostgreSQL** as its primary database via **SQLAlchemy 2.0 + `psycopg3` + Alembic**.

```text
Browser (3D Landing + Login + 5 Role Dashboards)
   │  REST JSON + JWT Bearer Token
   ▼
FastAPI Backend (/api/v1/*)  ──  RBAC + IDOR Guards + Rate Limit + Audit Logs
   │  SQLAlchemy 2.0 ORM + psycopg3 (SSL encrypted, PgBouncer pooler supported)
   ▼
Supabase Managed PostgreSQL (31 tables + RLS enabled on all tables)
   │
   └── Optional: Supabase Private Storage (`firstgear-private-docs`, signed URLs only)
```

---

## 1. Ready-to-Run SQL Suite (`backend/supabase/`)

Every SQL script is generated directly from the live SQLAlchemy models and Alembic migrations (`head: e7a1c4b9f205`), compiled for PostgreSQL with zero SQLite artifacts:

| Order | File | Purpose |
| :---: | :--- | :--- |
| 1 | `backend/supabase/01_schema.sql` | Full PostgreSQL schema (**31 ORM tables + `alembic_version`**, 101 indexes, 53 FK constraints, `SERIAL` PKs, `NUMERIC(10,2)`, `BOOLEAN`, `now()` defaults) |
| 2 | `backend/supabase/02_rls_security.sql` | Enables **Row Level Security (RLS)** on all 32 tables and revokes direct `anon`/`authenticated` PostgREST access |
| 3 | `backend/supabase/03_storage_buckets.sql` | Creates the private `firstgear-private-docs` Storage bucket (`public = false`, 5 MB limit, PDF/JPEG/PNG/WEBP only) |
| 4 | `backend/supabase/04_verify_supabase.sql` | Verification queries (Alembic revision, 32 tables, RLS enabled everywhere, FK count, private bucket check) |
| 5 | `backend/supabase/05_seed_reference.sql` | Optional **non-PII** reference seed data only (`roles`, 4 `courses`, `mock_tests`, 16 Indian road-sign `questions`, default `system_settings`) |

> To regenerate `01_schema.sql`, `02_rls_security.sql`, and `05_seed_reference.sql` after any future schema/migration update:
> ```powershell
> cd backend
> .venv\Scripts\python.exe -m scripts.generate_supabase_sql
> ```

---

## 2. Create Your Supabase Project

1. Sign in at [supabase.com](https://supabase.com) and create a project (`ap-south-1` Mumbai recommended for Pune latency).
2. Open **Connect → Connection Strings**:
   - **Transaction Pooler (port `6543`)** — recommended for deployed FastAPI:
     ```text
     DATABASE_URL=postgresql+psycopg://postgres.<PROJECT_REF>:<DB_PASSWORD>@aws-0-ap-south-1.pooler.supabase.com:6543/postgres?sslmode=require
     ```
   - **Direct Connection (port `5432`)** — recommended for Alembic DDL migrations & data copy:
     ```text
     DATABASE_URL=postgresql+psycopg://postgres:<DB_PASSWORD>@db.<PROJECT_REF>.supabase.co:5432/postgres?sslmode=require
     ```

The backend automatically:
- Normalizes `postgres://` and `postgresql://` URLs to `postgresql+psycopg://`.
- Enforces `sslmode=require` on `*.supabase.co` and `*.supabase.com` hosts.
- Uses `NullPool` and disables prepared statements (`prepare_threshold=None`) when using port `6543` / `pooler.supabase.com`.

---

## 3. Initialize the Supabase Database (Two Options)

### Option A — Supabase SQL Editor (Fastest)
Paste and run in order inside **Supabase Dashboard → SQL Editor**:
1. `backend/supabase/01_schema.sql`
2. `backend/supabase/02_rls_security.sql`
3. `backend/supabase/03_storage_buckets.sql`
4. `backend/supabase/05_seed_reference.sql` *(optional non-PII reference data)*
5. `backend/supabase/04_verify_supabase.sql` *(confirm `32` tables, `e7a1c4b9f205`, RLS enabled on all tables, private bucket)*

### Option B — Alembic CLI (from `backend/`)
```powershell
cd backend
$env:DATABASE_URL="postgresql+psycopg://postgres:<DB_PASSWORD>@db.<PROJECT_REF>.supabase.co:5432/postgres?sslmode=require"
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m scripts.verify_database
```
Then run `02_rls_security.sql` and `03_storage_buckets.sql` in the SQL Editor.

---

## 4. Populate Demo Accounts or Migrate Existing SQLite Data

### Fresh Demo Seed (strong policy-compliant passwords)
```powershell
cd backend
$env:DATABASE_URL="postgresql+psycopg://postgres:<DB_PASSWORD>@db.<PROJECT_REF>.supabase.co:5432/postgres?sslmode=require"
.venv\Scripts\python.exe -m scripts.seed
```

### Safe Copy from Local `firstgear.db` (preserves PKs, resets PG sequences)
```powershell
cd backend
# Dry-run preview (reads SQLite only, writes nothing to Supabase)
$env:TARGET_DATABASE_URL="postgresql+psycopg://postgres:<DB_PASSWORD>@db.<PROJECT_REF>.supabase.co:5432/postgres?sslmode=require"
$env:DRY_RUN="true"
.venv\Scripts\python.exe -m scripts.migrate_sqlite_to_postgres

# Actual transactional migration (aborts safely if Supabase `users` table is non-empty!)
$env:DRY_RUN="false"
.venv\Scripts\python.exe -m scripts.migrate_sqlite_to_postgres
```

---

## 5. Configure `backend/.env`

Copy `backend/.env.example` → `backend/.env` and set:
```env
ENV=production
SECRET_KEY=<generate-48-byte-random-secret>
DATABASE_URL=postgresql+psycopg://postgres.<PROJECT_REF>:<DB_PASSWORD>@aws-0-ap-south-1.pooler.supabase.com:6543/postgres?sslmode=require
SUPABASE_URL=https://<PROJECT_REF>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<server-side-only-secret>
SUPABASE_STORAGE_BUCKET=firstgear-private-docs
AUTO_CREATE_SCHEMA=false
```

> **Security**: Never commit `.env`, never expose `SECRET_KEY`, `DATABASE_URL`, or `SUPABASE_SERVICE_ROLE_KEY` in frontend code. `backend/app/services/supabase_storage.py` uses `SUPABASE_SERVICE_ROLE_KEY` strictly on the server for short-lived signed URLs.

---

## 6. Start the Application (Native Windows)

```powershell
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Verify connectivity:
```powershell
.venv\Scripts\python.exe -m scripts.verify_database
```
When connected to PostgreSQL, `verify_database` prints server version, SSL encryption status (`pg_stat_ssl`), Alembic revision, all 31 table row counts, FK constraint count, and RLS status across all public tables.

---

## 7. Backup & Recovery

```powershell
# Full binary backup
pg_dump "postgresql://postgres:<DB_PASSWORD>@db.<PROJECT_REF>.supabase.co:5432/postgres?sslmode=require" -Fc -f firstgear_backup.dump

# Restore
pg_restore --clean --no-owner -d "postgresql://postgres:<DB_PASSWORD>@db.<PROJECT_REF>.supabase.co:5432/postgres?sslmode=require" firstgear_backup.dump
```

*(Supabase Pro plans also include daily automated backups and Point-in-Time Recovery.)*

> **Note**: No live Supabase credentials are configured in this local environment, so remote PostgreSQL execution has not yet been tested here. Every SQL file above was compiled and verified offline against PostgreSQL syntax via SQLAlchemy/Alembic.
