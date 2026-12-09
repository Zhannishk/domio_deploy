# DOMIO — Architecture

## Shape

A modular monolith. One Django project, one PostgreSQL database, one Redis broker, one Next.js frontend. No microservices.

```
browser ──► Next.js (App Router, BFF)  ──► Django REST API (/api/v1/) ──► PostgreSQL
                │  httpOnly cookies            │                     ├─► Redis (Celery broker)
                │  /api/proxy/[...path]        │                     └─► Private file storage
                                               └─ Celery worker / beat
```

- The browser never receives a JWT. Tokens live in httpOnly cookies set by Next.js route handlers. `/api/proxy/[...path]` forwards requests to the backend and refreshes the access token once on 401.
- The frontend talks to the backend only through `/api/v1/`. It never touches PostgreSQL.

## Backend layout

Each app under `backend/apps/` owns one domain:

| App | Responsibility |
|---|---|
| `accounts` | User model (email login), registration, JWT, profile, admin user management |
| `roles` | Role and permission models, grant/revoke services, DRF permission classes |
| `properties` | Property, ownership and representation claims |
| `listings` | Listing, photos, filters, catalog queryset, lifecycle services |
| `moderation` | Admin approval queue for listings |
| `verification` | Admin queue for ownership and representation claims |
| `deals` | Deal requests, deals, terms versions, approvals, tasks, comments, activity, completion |
| `professionals` | Profiles, qualification documents, invitations, assignments |
| `documents` | Document and version models, validation, private storage, signed links, review |
| `notifications` | Notification model, `notify()`, channels, email outbox, Celery send task |
| `subscriptions` | Plans, subscriptions, promotions, payment provider boundary |
| `audit` | Append-only audit log |
| `common` | Exception handler, pagination, `seed_dev` command |

Layering inside an app:
- **Views** are thin: parse input, call a service, return a serializer.
- **Serializers** validate shape and represent data. They hold no business decisions.
- **Services** (`services.py`) hold business logic and run inside transactions. Row locks use `select_for_update`.
- **Permissions** (`permissions.py`, `access.py`) decide who may do what.

Errors: services raise `DomainError` subclasses with a stable `code`. `domio_exception_handler` returns `{"error": {"code", "message", "details"}}`.

## Concurrency

- Competing writes to the same listing or deal lock the row first (`select_for_update`).
- The database enforces what code must not break, with partial unique indexes:
  - `one_active_deal_per_listing` — at most one deal not COMPLETED or CANCELLED per listing.
  - `uniq_pending_request_per_buyer_listing`.
  - `uniq_open_invitation_per_professional`.
  - `uniq_live_assignment_per_professional`.
- Savepoints (`transaction.atomic()`) wrap creates that may hit a unique constraint, so the outer transaction survives an `IntegrityError`.
- A test runs concurrent accepts on PostgreSQL to check that only one wins.

## Files

- All documents are stored behind `PrivateStorage` (`apps/documents/storage/`).
  - `LocalPrivateStorage` (development): signed tokens carry their expiry inside the signed payload, so the client cannot extend it.
  - `S3PrivateStorage` (production): boto3 presigned URLs.
- Selection through `STORAGE_BACKEND`.
- Uploads are validated for extension allowlist, size, and magic-byte signature before storage.

## Asynchronous work

- Celery with Redis.
  - `expire_stale_deal_requests` expires requests past their TTL.
  - `send_task_deadline_reminders` reminds about overdue mandatory tasks.
  - `send_notification_email` sends queued emails with retries and records status.
- Celery beat schedules the periodic tasks (`CELERY_BEAT_SCHEDULE`).
- Notifications dispatch with `transaction.on_commit`, so workers never see uncommitted data.

## Frontend layout

- Next.js 15 App Router, React 19, TypeScript, Tailwind.
- `src/app/(app)/` — authenticated pages behind a server-side guard (`requireUser()`).
- `src/app/*` — public pages (landing, catalog, listing detail, professionals, login, register).
- `src/app/api/` — BFF route handlers: auth cookies, proxy, session refresh.
- `src/lib/` — `api-client.ts` (browser), `backend.ts` (server), `session.ts` (cookies), `types.ts` (API shapes), `format.ts`.
- `src/i18n/` — all user-facing Russian text (`ru.ts`, `ru-app.ts`).
- Data fetching: TanStack Query for client pages; server components for the guard and simple lists.
- Forms: react-hook-form with zod schemas. Validation messages come from `i18n`.

## Deployment

`docker-compose.yml` runs db (Postgres 16), redis, backend (Django with runserver for development), celery worker, celery beat, and frontend. The backend container runs `makemigrations` and `migrate` at start. That is for development only; production should commit migrations and run `migrate` alone.
