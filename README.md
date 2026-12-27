# FirstGear Driving School Management System

A secure, bright luxury 3D SaaS platform built for **FirstGear Driving School (Pune, India)** covering the full learner journey:

`Enquiry → Registration → Digital Enrollment → Lesson Booking → Driving Lessons → Progress Tracking → Mock Test → Learner's Licence → RTO Test → Licence Obtained → Payment Completion`

## Tech Stack
- **Backend**: Python 3.12+/3.14, **FastAPI**, **SQLAlchemy 2.0**, **Alembic** (**31 tables**), **Pydantic v2**, **JWT + bcrypt (`rounds=12`)**, **psycopg3** (`postgresql+psycopg`)
- **Primary Database**: **Supabase Managed PostgreSQL** (`sslmode=require`, pooler `6543` & direct `5432` supported). Offline local testing fallback: **SQLite** (`firstgear.db`, blocked in `ENV=production`).
- **Frontend**: Bright luxury light-theme 3D SaaS SPA (`frontend/dist/`) with a zero-dependency **3D winding road hero**, **interactive 360° dual-control sedan/scooter showroom**, floating glassmorphism cards, **collapsible light-glass sidebar**, SVG analytics charts, HTML5 Canvas signature pad, SVG Indian road signs, and print-ready GST invoices.
  - *Note*: Node.js/npm is not installed in this local environment, so the frontend ships as editable modular ES6 JS/CSS assets in `frontend/dist/assets/` requiring zero build step. All backend APIs (`/api/v1/*`) remain cleanly decoupled for any React + Vite client.

## Architecture

```text
Browser (3D Landing + Secure Login + 5 Role Dashboards)
   │  REST JSON + JWT Bearer Token
   ▼
FastAPI Backend (/api/v1/*)  ──  Rate Limiting + Security Headers + RBAC + Audit Logs
   │  SQLAlchemy 2.0 ORM + Alembic Migrations (31 tables)
   ▼
Supabase Managed PostgreSQL (SSL encrypted, PgBouncer pooler supported)
```

## Native Local Setup (Windows PowerShell — Zero External Runtimes Needed)

```powershell
cd "C:\Users\Ashok Parmar\.gemini\antigravity\scratch\firstgear-driving-school\backend"

# 1. Create virtual environment (first time only)
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt

# 2. Configure environment (point DATABASE_URL to Supabase PostgreSQL for deployment)
Copy-Item .env.example .env

# 3. Apply all Alembic migrations (31 tables)
.venv\Scripts\python.exe -m alembic upgrade head

# 4. Verify database connectivity, Alembic revision, tables & foreign keys
.venv\Scripts\python.exe -m scripts.verify_database

# 5. Start FastAPI (serves API + Frontend SPA)
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open in your browser:
- **Application**: http://127.0.0.1:8000
- **API Docs (development only; disabled in `ENV=production`)**: http://127.0.0.1:8000/docs
- **Health Probe**: http://127.0.0.1:8000/api/health

## Supabase PostgreSQL Migration

Full step-by-step setup, ready-to-paste `backend/supabase/` SQL suite (`01_schema.sql` → `05_seed_reference.sql`), SSL/pooler configuration, safe SQLite data copy, RLS security notes, private Storage helper, and `pg_dump` backup/recovery are documented in **[SUPABASE_MIGRATION.md](SUPABASE_MIGRATION.md)**.

## Core Modules Built
- **Auth, Privacy & Security**: Clean login gate (zero public demo buttons or hardcoded passwords), show/hide password, forgot/reset password (SHA-256 hashed single-use tokens), server-side JWT logout revocation (`revoked_tokens`), per-IP rate limiting (`429`), strict learner-only registration (Indian phone format, strong password, confirm password, Privacy/Terms consent), strict RBAC + IDOR enforcement across all 5 roles, and Admin-only **Audit & Security Logs** (`audit_logs`) with user activation/deactivation.
- **A. Enquiries & Learners**: Call/walk-in/WhatsApp capture, inline status updates, trial lessons, zero-reentry conversion to enrolled learner + invoice + licence record, private document uploads (authenticated & audit-logged), full learner history, digital canvas signature pad.
- **B. Smart Lesson Scheduling**: 06:00–20:00 operating hours, morning (`06:00–14:00`) / evening (`12:00–20:00`) shifts, 15-minute start intervals, car 45m / scooter 30m / refresher 60m, woman instructor preference, home pick-up, triple anti-double-booking (`409` for instructor, vehicle, and learner), reschedule modal with notifications, `<3h` late-cancel deduction rule, cancel-after-start blocked, extra lesson auto-invoicing (`₹450` configurable), and 24-hour reminders.
- **C. Progress Tracking**: 6-skill 1–5 grading, readiness %, instructor handover log, consent-gated parent read-only view.
- **D. Theory & Mock Tests**: 16 Indian road-sign & traffic-rule questions with inline SVG road signs, countdown timer, auto-scoring, answer explanations, history, readiness badge, and Admin Question Bank CRUD.
- **E. Licence & RTO Management**: Stage pipeline from docs collected to DL obtained, 30-day minimum wait after LL issue, 6-month LL expiry & alerts, practice-car allocation on test day, fail → extra lessons + retest, pass → review request + next-course offer.
- **F. Fleet & Breakdown Management**: 18 vehicles (12 dual-control cars + 6 scooters) + Add Vehicle, expiry alerts, fuel logs, maintenance logs, 1-click breakdown → affected lessons → reassign replacement + auto-notify, traffic fine driver auto-tracing + Mark Paid.
- **G. Fees, GST Invoices, Expenses & Payouts**: Configurable GST, separate pass-through govt RTO fees, Cash/Card/UPI partial/full payments, payment refunds, operational expenses ledger, printable GST invoice, due reminders, deduplicated hourly instructor payouts.
- **H. Admin Analytics & Attendance**: Real DB-computed KPIs (learners, enquiries, conversion %, attendance rate, today/week/month revenue, net revenue, outstanding dues, 1st-attempt RTO pass rate), SVG charts, instructor leaderboard, breakdowns table, print report & CSV export.

## Running Automated Tests
Tests run against an isolated temporary SQLite database (`tests/conftest.py`) and never modify `firstgear.db`:
```powershell
cd backend
.venv\Scripts\python.exe -m pytest -v
```
Current suite: **25/25 passing** (auth/RBAC, strong password policy & reset/change session invalidation, rate limiting, logout token revocation, IDOR guards, anti-enumeration, Supabase URL/SSL/pooler & production secret guards, security headers, phone validation, triple conflict prevention, 30-day RTO rule, parent consent, breakdowns, payouts, expenses, refunds, and analytics).

## Development Seed Data (Local Only)
To populate local sample data:
```powershell
cd backend
.venv\Scripts\python.exe -m scripts.seed
```
> **Warning**: Never run `scripts/seed.py` with sample passwords in production without changing all account passwords immediately.
