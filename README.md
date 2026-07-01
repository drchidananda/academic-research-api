# Academic Research API

[![CI](https://github.com/drchidananda/academic-research-api/actions/workflows/ci.yml/badge.svg)](https://github.com/drchidananda/academic-research-api/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-teal)
![License](https://img.shields.io/badge/license-MIT-green)
![Coverage](https://img.shields.io/badge/coverage-94%25-brightgreen)

A production-style, role-based REST API for managing academic research projects, student
supervisions, and submissions. Built with FastAPI, SQLAlchemy 2.0, PostgreSQL, JWT
authentication, and a fully tested, containerized architecture.

## Quick start

```bash
git clone https://github.com/drchidananda/academic-research-api.git
cd academic-research-api
cp .env.example .env          # then set a real SECRET_KEY (openssl rand -hex 32)
docker compose up --build
```

API docs: `http://localhost:8000/docs` · Health check: `http://localhost:8000/health`

## Tech stack

- **Framework:** FastAPI (async-ready, auto-generated OpenAPI/Swagger docs)
- **ORM / DB:** SQLAlchemy 2.0 (declarative, typed `Mapped[...]` models) + PostgreSQL
- **Migrations:** Alembic
- **Auth:** JWT access + refresh tokens (`python-jose`), password hashing via `passlib[bcrypt]`
- **Testing:** Pytest + `pytest-cov`, 52 tests, 94% line coverage
- **Containerization:** Docker + Docker Compose

## Domain model

| Entity | Description |
|---|---|
| **User** | `email`, `hashed_password`, `full_name`, `role` (`admin` / `supervisor` / `student`), `is_active` |
| **Project** | A research project owned by one supervisor; has a `status` (`proposed`/`active`/`completed`/`archived`) |
| **ProjectEnrollment** | Many-to-many link enrolling a student in a project |
| **Submission** | A student's submitted work against a project; tracks `status`, `grade`, `feedback`, and who reviewed it |

## Role-based access control

| Action | Admin | Supervisor | Student |
|---|---|---|---|
| Create project | ✅ (for any supervisor) | ✅ (for themselves only) | ❌ |
| Manage/delete own project | ✅ | ✅ (owner only) | ❌ |
| Enroll/unenroll students | ✅ | ✅ (own projects only) | ❌ |
| View project | ✅ (all) | ✅ (own) | ✅ (if enrolled) |
| Create submission | ❌ | ❌ | ✅ (if enrolled) |
| Edit own submission | — | — | ✅ (only before review) |
| Review/grade submission | ✅ | ✅ (own projects only) | ❌ |
| Manage users | ✅ | ❌ | ❌ |

Admin accounts can never be created through public `/auth/register` — only via the admin-only
`/users` endpoint or the `scripts/create_admin.py` bootstrap script.

## Project layout

```
app/
  core/       # settings, JWT + password hashing
  db/         # engine/session, declarative base
  models/     # SQLAlchemy ORM models
  schemas/    # Pydantic request/response models
  crud/       # DB access functions (no HTTP concerns)
  api/v1/     # routers, dependency-injected RBAC guards
alembic/      # migrations
tests/        # pytest suite (conftest fixtures + one file per resource)
scripts/      # create_admin.py bootstrap
```

## Running locally with Docker (recommended)

1. Copy the env template and fill in a real secret key:

   ```bash
   cp .env.example .env
   # generate one: openssl rand -hex 32
   ```

2. Start Postgres + the API:

   ```bash
   docker compose up --build
   ```

   This runs Alembic migrations automatically on container start (see
   `docker/entrypoint.sh`), then serves the API at `http://localhost:8000`.

3. Create the first admin account:

   ```bash
   docker compose exec app python scripts/create_admin.py
   ```

4. Open the interactive API docs:

   - Swagger UI: `http://localhost:8000/docs`
   - ReDoc: `http://localhost:8000/redoc`
   - Raw OpenAPI schema: `http://localhost:8000/api/v1/openapi.json`

## Running tests

Against a real Postgres instance (uses the same `db` service as dev, isolated per-test via a
rolled-back transaction, so no separate test database is needed):

```bash
docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm app pytest
```

Locally without Docker (falls back to a local SQLite file unless `TEST_DATABASE_URL` is set):

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements-dev.txt
pytest
```

Coverage report (terminal + `htmlcov/index.html`) is generated automatically per `pyproject.toml`.

## Database migrations

```bash
# generate a new migration after changing models
docker compose exec app alembic revision --autogenerate -m "describe change"

# apply migrations
docker compose exec app alembic upgrade head
```

## API overview

| Method | Path | Access |
|---|---|---|
| POST | `/api/v1/auth/register` | Public (student/supervisor only) |
| POST | `/api/v1/auth/login` | Public |
| POST | `/api/v1/auth/refresh` | Public (valid refresh token) |
| GET/PATCH | `/api/v1/users/me` | Authenticated |
| GET/POST | `/api/v1/users` | Admin |
| GET/PATCH/DELETE | `/api/v1/users/{id}` | Admin |
| GET/POST | `/api/v1/projects` | Authenticated (scoped by role) |
| GET/PATCH/DELETE | `/api/v1/projects/{id}` | Owner supervisor / Admin |
| POST/GET | `/api/v1/projects/{id}/enrollments` | Owner supervisor / Admin |
| DELETE | `/api/v1/projects/{id}/enrollments/{student_id}` | Owner supervisor / Admin |
| GET/POST | `/api/v1/submissions` | Authenticated (scoped by role) |
| GET/PATCH/DELETE | `/api/v1/submissions/{id}` | Owning student / project supervisor / Admin |
| POST | `/api/v1/submissions/{id}/review` | Project supervisor / Admin |

Full request/response schemas are available in the live Swagger docs at `/docs`.

## Deploying to a public URL

This project ships **deployment-ready** (Dockerfile, health check, migrations-on-start) but is
not deployed by default. To put it on a public URL:

- **Render / Railway / Fly.io:** point the platform at this repo, it will build the `Dockerfile`
  directly. Add a managed Postgres instance and set `DATABASE_URL`, `SECRET_KEY`, and the
  `FIRST_ADMIN_*` env vars in the platform's dashboard.
- **Any VPS:** `docker compose up -d --build` behind a reverse proxy (e.g. Caddy or Nginx) with
  TLS termination.

Remember to set a strong, unique `SECRET_KEY` and disable `BACKEND_CORS_ORIGINS=*` in production.

## Security notes

- Passwords are hashed with bcrypt (never stored or returned in plaintext).
- JWTs are short-lived access tokens (30 min default) + longer-lived refresh tokens (7 days),
  each tagged with a `type` claim so one can't be used in place of the other.
- Role checks are enforced server-side on every mutating endpoint — never trust client-supplied
  role/ownership fields (e.g. a supervisor can never assign a project to themselves via a
  forged `supervisor_id`).

## CI

Every push and pull request runs the full pipeline via GitHub Actions (`.github/workflows/ci.yml`):
Ruff lint → Black format check → Alembic migration → Pytest with an 80% coverage gate, against a
real Postgres service container.

## License

MIT — see [LICENSE](LICENSE).
