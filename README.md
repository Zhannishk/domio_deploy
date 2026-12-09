# DOMIO

Transaction platform for secondhand apartments in Almaty. Covers listings with verification, offers, agreed terms, a deal room, documents, professional checks and completion.

Status: the code is written but has **not yet been run end to end**. Follow the steps below and report what fails. See `docs/DEVELOPMENT_ROADMAP.md` for what is verified and what is not.

## What is in the repo

| Path | Contents |
|---|---|
| `backend/` | Django 5.2 + DRF API at `/api/v1/`, Celery worker and beat |
| `frontend/` | Next.js 15 (App Router) UI in Russian; talks to the backend through a cookie-based BFF |
| `docs/` | PRD, business rules, architecture, ERD, API spec, security, roadmap, open questions |
| `mobile/` | Mobile plan and API contract notes (no app yet) |
| `docker-compose.yml` | PostgreSQL 16, Redis 7, backend, Celery worker, Celery beat, frontend |

Read `AGENTS.md` before changing deal, listing, document or professional logic.

## Quick start with Docker

Requirements: Docker with Compose v2.

```bash
cp .env.example .env
# Edit .env: set DJANGO_SECRET_KEY to a long random value.
# Set DEV_SEED_PASSWORD if you want your own local password for the seed users.

docker compose up --build
```

On first start the backend container runs:
1. `makemigrations` (development only; generates migration files for every app),
2. `migrate`,
3. `seed_dev` (refused unless `DJANGO_DEBUG=1`),
4. `runserver` on port 8000.

Then open:

| What | URL |
|---|---|
| Web app | http://localhost:3000 |
| API docs (Swagger UI) | http://localhost:8000/api/v1/docs/ |
| OpenAPI schema | http://localhost:8000/api/v1/schema/ |
| Django admin login | not exposed in the current URL configuration; use the admin-api endpoints |

Seed logins (password from `DEV_SEED_PASSWORD`, default `DevPassword-2026!`):

| Email | Role |
|---|---|
| admin@domio.local | ADMIN |
| seller@domio.local | SELLER |
| buyer@domio.local | BUYER |
| realtor@domio.local | REALTOR |
| lawyer@domio.local | LAWYER (verified) |

The seed also creates one verified, active apartment listing.

## Run the tests

```bash
docker compose run --rm backend pytest
```

Frontend unit tests (Vitest) and end-to-end tests (Playwright) are **not written yet**. When they exist:

```bash
docker compose run --rm frontend npm test
cd frontend && npx playwright test   # requires the stack running
```

Concurrency tests for accepting offers run against PostgreSQL. Use the compose database, not SQLite.

## Run without Docker (for development)

Backend:

```bash
cd backend
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export POSTGRES_HOST=localhost REDIS_URL=redis://localhost:6379/0
python manage.py makemigrations
python manage.py migrate
python manage.py seed_dev
python manage.py runserver
```

Frontend:

```bash
cd frontend
npm install
export API_INTERNAL_URL=http://localhost:8000/api/v1
npm run dev
```

## Configuration

All settings come from environment variables. `.env.example` lists them with safe placeholders.

- `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`
- `POSTGRES_*`, `REDIS_URL`
- `JWT_ACCESS_MINUTES`, `JWT_REFRESH_DAYS`
- `STORAGE_BACKEND` (`local` for development, `s3` for production), `PRIVATE_MEDIA_ROOT`, `SIGNED_URL_TTL_SECONDS`, `S3_*`
- `EMAIL_*`, `FRONTEND_BASE_URL`
- `PAYMENT_PROVIDER` (empty = no provider; payment endpoints return 503)
- `API_INTERNAL_URL` (server-side frontend calls), `NEXT_PUBLIC_API_BASE_URL`

## Known limitations

- Online payments are not implemented.
- Migrations are generated at container start, not committed. Commit them before sharing an environment.
- The payment webhook is not signature-verified; it cannot be used until a provider is added.
- No rate limiting, password reset or email verification yet (see `docs/SECURITY.md`).
- UI is Russian only.

## Troubleshooting

- Backend fails with "relation does not exist": migrations were not created. Run `python manage.py makemigrations && python manage.py migrate`.
- Frontend pages fail on the server but the browser works: check `API_INTERNAL_URL`. Inside Docker it must be `http://backend:8000/api/v1`.
- `seed_dev` refuses to run: set `DJANGO_DEBUG=1`.
