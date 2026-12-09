# DOMIO — Development roadmap

Status key: **done** = written in the repository; **verified** = compiled and tested by a person; **open** = not started or incomplete.

Current state: all backend apps and the frontend pages are **written, not yet verified**. The first milestone is verification, not new features.

## Milestone 0 — Make the codebase run (next)

- [ ] Generate and commit migrations for every app (`makemigrations`). Remove the development-only `makemigrations` from the compose start command once committed.
- [ ] `docker compose up`, `seed_dev`, and the backend test suite passing.
- [ ] Frontend `npm install`, `tsc --noEmit`, `next build` passing.
- [ ] Fix the known issues listed in OPEN_QUESTIONS (accept with an unknown request id, unreachable 501 branch in the webhook, listing ownership claim creating two rows).
- [ ] Replace remaining hardcoded Russian in the BFF route messages and `api-client.ts` fallback with `ru`/`ruApp`.

## Milestone 1 — Verified core

- [ ] Backend tests: accounts, roles, listings, deal requests (including the concurrent accept test on PostgreSQL), deal lifecycle, professionals, documents.
- [ ] Add missing tests: terms approval flow, completion blockers, dispute resume and cancel, notification dispatch on commit, signed-link expiry, plan quota enforcement.
- [ ] Frontend component tests (Vitest): forms validate, status badges show "Не подтверждено" for unverified listings.
- [ ] Playwright journeys: register, publish listing (seller), offer and accept (buyer and seller), agree terms, upload and review a document, complete a deal.
- [ ] Add a CI workflow that runs the backend tests and the frontend typecheck and build.

## Milestone 2 — Hardening before any public use

- [ ] Payment webhook signature verification (once a provider is chosen).
- [ ] Rate limiting on auth and write endpoints.
- [ ] Password reset and email verification.
- [ ] Malware scanning for uploads.
- [ ] Admin MFA.
- [ ] S3 production configuration checked in staging.
- [ ] Account deletion and data retention policy.

## Milestone 3 — Operations

- [ ] Email delivery verified against a real provider; bounce handling.
- [ ] Monitoring and error tracking.
- [ ] Backups and restore drill for PostgreSQL and document storage.
- [ ] Runbook for moderation and verification queues.

## Milestone 4 — Product extensions (after validation)

- [ ] Online payments and escrow, after legal review of the flow.
- [ ] SMS and push notifications.
- [ ] Kazakh-language UI (`ru.ts` pattern extended to a second locale file).
- [ ] Mobile app per `mobile/README.md`.
- [ ] Notary e-signature integration.
- [ ] Automated document checks.

## Not planned yet

- Microservices. The monolith stays until a measured need appears.
- Public listing of secondary-market properties outside Almaty.
