# AGENTS.md — rules for contributors and coding agents

## Product rules (do not change without a documented issue)
- Read `docs/BUSINESS_RULES.md` before changing any deal, listing, document, or professional logic.
- Accepting a Deal Request starts a transaction. It does not mean final agreement to the price.
- Only one active Deal per Listing. Enforced in service code (`select_for_update`) and by a PostgreSQL partial unique index.
- Deal status is never changed by generic PATCH. Use the named service operations in `apps/deals/services.py`.
- Professional access requires both buyer and seller approval. Revocation keeps audit history.
- DISPUTED is a suspended state. Only a defined set of operations leaves it.
- A deal reaches COMPLETED only through `confirm_completion()`, which checks tasks, stages, and both confirmations.
- An unverified listing is never shown as verified.
- Payments are not simulated. `apps/subscriptions/payments.py` raises `PaymentProviderNotConfigured` until a real provider is configured.

## Architecture rules
- Modular monolith. No microservices.
- Frontend talks to the backend only through `/api/v1/`. It never touches PostgreSQL.
- Views: thin. Serializers: validation and representation only. Business logic: `services.py`. Authorization: `permissions.py`.
- Never trust role or status fields sent by the client.
- Money is `Decimal` / `NUMERIC(14,2)`. Timestamps are timezone-aware UTC.
- Files live in private storage behind `apps/documents/storage/`. Clients get short-lived signed URLs only.

## Working agreement
- Add or update tests with every change to business logic.
- Update `docs/API_SPEC.md` when an endpoint changes.
- Record unresolved product decisions in `docs/OPEN_QUESTIONS.md` and continue with a conservative default.
- Never commit secrets. Never hardcode credentials.
- All user-facing UI strings are Russian and live in `frontend/src/i18n/` (`ru.ts` for shared text, `ru-app.ts` for application pages). Components never hardcode user-facing text.

## Commands
- Backend tests: `docker compose run --rm backend pytest`
- Frontend tests: `docker compose run --rm frontend npm test`
- E2E: `cd frontend && npx playwright test` (requires the stack running)
