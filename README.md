# FirstGear Driving School Management System

A web application for driving schools that covers the whole learner journey, from first enquiry to driving licence. Built for FirstGear Driving School, Pune.

`Enquiry → Enrollment → Lesson Booking → Progress Tracking → Mock Test → Learner’s Licence → RTO Test → Payment`

## Features

- **Five roles:** Admin, Staff, Instructor, Learner and Parent, each with its own dashboard
- **Enquiries and learners:** lead capture, one-click enrollment, private document uploads, signature pad
- **Scheduling:** lesson booking with double-booking prevention for instructors, vehicles and learners
- **Progress tracking:** skill grading, readiness score, instructor notes, consent-based parent view
- **Theory:** road sign and traffic rule mock tests with a question bank
- **Licence and RTO:** stage tracking, 30-day rule enforcement, expiry alerts
- **Fleet:** fuel and maintenance logs, breakdown reassignment, traffic fine tracing
- **Finance:** GST invoices, payments, refunds, expenses, instructor payouts
- **Security:** JWT auth, bcrypt hashing, role-based access, rate limiting, audit logs

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12+, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2 |
| Database | SQLite (local development), Supabase PostgreSQL (production) |
| Frontend | HTML, CSS and JavaScript, served by FastAPI (no build step) |

## Project Structure

```text
.
├── backend/
│   ├── app/            # API routes, models, services, config
│   ├── alembic/        # Database migrations
│   ├── scripts/        # Seed, admin creation, verification
│   ├── supabase/       # SQL scripts for Supabase
│   ├── tests/          # Pytest suite
│   ├── .env.example
│   └── requirements.txt
├── frontend/dist/      # Web interface
├── SUPABASE_MIGRATION.md
└── README.md
```

## Installation

### Prerequisites

- [Python 3.12 or newer](https://www.python.org/downloads/) (on Windows, tick **Add Python to PATH**)
- [Git](https://git-scm.com/downloads)

Node.js is not required.

### 1. Clone the repository

```bash
git clone https://github.com/<your-username>/<your-repo>.git
cd <your-repo>/backend
```

### 2. Create a virtual environment and install dependencies

**Windows (PowerShell)**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

If activation is blocked, run `Set-ExecutionPolicy -Scope Process RemoteSigned` and try again.

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Run all the following commands from `backend/` with the virtual environment active.

### 3. Configure the environment

Generate a secret key:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Paste it into `SECRET_KEY` in `.env`. The default `DATABASE_URL` uses a local SQLite file, so no database server is needed.

### 4. Create the database

```bash
python -m alembic upgrade head
```

### 5. Add accounts (choose one)

**A clean system with your own admin account:**

```bash
python -m scripts.create_admin
```

**Or sample data for a demo (local use only):**

```bash
python -m scripts.seed
```

The seed script does nothing if the database already has users. Demo logins include `admin@firstgear.in`, `staff@firstgear.in` and `aarav@firstgear.in` (learner). Default passwords are defined in `scripts/seed.py`. To use your own, set `SEED_ADMIN_PASSWORD`, `SEED_STAFF_PASSWORD`, `SEED_INSTRUCTOR_PASSWORD`, `SEED_LEARNER_PASSWORD` and `SEED_PARENT_PASSWORD` as environment variables before seeding.

### 6. Run the application

```bash
python -m uvicorn app.main:app --reload
```

| Page | URL |
|---|---|
| Application | http://127.0.0.1:8000 |
| API docs (development only) | http://127.0.0.1:8000/docs |
| Health check | http://127.0.0.1:8000/api/health |

## Using Supabase (Production)

1. Create a project at [supabase.com](https://supabase.com).
2. In `backend/.env`, set:

   ```env
   ENV=production
   SECRET_KEY=<your-generated-secret>
   DATABASE_URL=postgresql+psycopg://postgres.<PROJECT_REF>:<DB_PASSWORD>@<POOLER_HOST>:6543/postgres?sslmode=require
   ```

   Copy the host from the Supabase **Connect** panel.
3. Run `python -m alembic upgrade head`.
4. In the Supabase SQL Editor, run `supabase/02_rls_security.sql` and then `supabase/03_storage_buckets.sql`.
5. Run `python -m scripts.create_admin`. Do not seed demo data in production.
6. Start the app without `--reload`.

See [SUPABASE_MIGRATION.md](SUPABASE_MIGRATION.md) for data migration and backups.

## Running Tests

```bash
python -m pytest -v
```

Tests use a temporary SQLite database.

## Troubleshooting

| Problem | Fix |
|---|---|
| `No module named app` or `scripts` | Run the command from `backend/` |
| `No module named fastapi` | Activate the virtual environment, then reinstall requirements |
| `no such table` | Run `python -m alembic upgrade head` |
| Port 8000 already in use | Add `--port 8001` to the run command |
| Security error at startup | In production, use a `SECRET_KEY` of 32+ characters and a PostgreSQL URL |

## Known Limitations

- “Forgot password” creates a reset token but does not email it. Email delivery still needs to be added.
