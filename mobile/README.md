# DOMIO mobile — plan and API contract

No mobile app exists yet. This folder holds the plan so the backend and the web app stay compatible with a later mobile client.

## Recommended approach

- **Flutter** for iOS and Android from one codebase. Dart code is kept in `mobile/` when started.
- Talk to the existing REST API at `/api/v1/`. No separate mobile backend.
- Share no business logic with the web. The server decides every rule; the app shows states and sends named actions.

## Authentication on mobile

- Use `POST /auth/login/` and `POST /auth/refresh/` directly.
- Store tokens in the platform secure store (Keychain on iOS, Keystore on Android). Never in plain preferences.
- The access token lasts 15 minutes; refresh before it expires and handle 401 by re-login. Refresh tokens rotate and the previous one is blacklisted, so a refresh must be stored atomically.
- No cookie BFF on mobile. The web BFF exists only because browsers should not hold JWTs.

## Screens for the first version

1. Sign in and register (buyer, seller, realtor).
2. Catalog with the same filters as the web (`GET /listings/`).
3. Listing detail with photos (signed links, refreshed when expired) and an offer form.
4. My offers (buyer) and received offers (seller): accept or reject.
5. Deals list and deal room: overview with current terms, terms approval, checklist tasks, comments.
6. Notifications list and unread count (`GET /notifications/`, `GET /notifications/unread-count/`).

Out of the first version: document review, admin queues, professional management. Those stay on the web.

## Contract rules the app depends on

- Every list the app shows is paginated except the endpoints marked unpaginated in `docs/API_SPEC.md`. Handle both shapes.
- Errors arrive as `{"error": {"code", "message", "details"}}`. Map `code` to localized text in the app; never show raw server text as the only message.
- Deal status changes use the named transition endpoint, never a generic update.
- Signed document and photo links are short-lived. Do not cache them longer than their expiry.
- Money is a decimal string. Parse it as decimal, never as a floating-point number.

## Push notifications (not implemented)

Push is listed as an open item in the roadmap. When added, the backend will register device tokens and send push through the notification channel layer. The app will need a token registration endpoint, which does not exist yet.

## Localization

Russian first, matching the web. Keep strings in one resource file so a Kazakh locale can be added later.

## Next steps

1. Confirm the API contract against the generated OpenAPI schema once the backend runs.
2. Decide Flutter versus native, with the team that will maintain it.
3. Build the sign-in and catalog screens as the first vertical slice against a running backend.
