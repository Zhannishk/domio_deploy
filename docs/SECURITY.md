# DOMIO — Security

This document records the controls in place and the ones still missing. Keep it honest: a control listed here must exist in code.

## Controls in place

**Authentication**
- Email and password. Passwords are hashed by Django's password hashers.
- JWT access tokens (15 minutes) and refresh tokens (7 days). Rotation blacklists the old refresh token (`BLACKLIST_AFTER_ROTATION`). Logout blacklists the current refresh token.
- The browser never holds a JWT. The Next.js BFF stores tokens in httpOnly, sameSite=lax cookies (`domio_access`, `domio_refresh`). The proxy refreshes once on 401 and clears cookies if the refresh fails.
- The proxy rejects path traversal before forwarding.

**Authorization**
- Permission classes check roles on the server (`apps/roles/permissions.py`). The frontend hides navigation but is never trusted.
- Client-supplied role and status fields are ignored or refused. Registration accepts only self-assignable roles.
- Object access is checked per request. Unreadable documents return 404, so existence is not revealed.
- Professional access to a deal needs an active assignment approved by both parties.
- No self-review of documents. No self-revocation of the admin role.

**Data integrity**
- Row locks (`select_for_update`) on listings and deals for state changes.
- Partial unique indexes enforce one active deal per listing and one pending request per buyer and listing.
- Money is `NUMERIC`. Business logic is in services, not views.

**Files**
- Documents and listing photos are stored in private storage, outside any public web root.
- Uploads are checked for extension allowlist, size and magic-byte signature.
- Clients receive only short-lived signed links. Local signed tokens carry their own expiry inside the signed payload, so the client cannot extend it.
- Downloads are audited.

**Audit**
- An append-only `AuditLog` records status changes, verification decisions, document access and admin actions.

**Frontend**
- Security headers set in `next.config.mjs`.
- User-supplied text is rendered as text, not HTML.

**Operations**
- `seed_dev` refuses to run unless DEBUG is on. Its default password is for local use only and is read from `DEV_SEED_PASSWORD`.
- Secrets come from environment variables. `.env.example` contains placeholders only.

## Known gaps (do not treat as solved)

1. **Payment webhook is unauthenticated and unverified.** `PaymentWebhookView` has `AllowAny` and no signature check. Today it returns 503 because no provider is configured, but once a provider is added the webhook must verify the provider signature before it changes any state. Blocked until that work is done.
2. **Rate limiting is not implemented** on login, registration, offer creation, or document upload. Add before public launch.
3. **Account lockout and password reset are not implemented.** Password reset needs a token flow and is not written.
4. **Email verification is not required** before using the platform.
5. **Malware scanning** of uploads is not implemented. Documents are stored after format checks only.
6. **Storage configuration**: the local storage backend is for development only. Production must use S3 with private buckets and a server-side encryption setting, and must not use the local backend.
7. **CSRF and cookie scope**: cookies are sameSite=lax. The BFF routes accept state-changing requests from any origin that can send a cookie; confirm this with a review before launch, and consider a CSRF token on mutating BFF routes.
8. **Dependency and image scanning** is not in CI yet.
9. **Personal data retention and deletion** (user request to delete an account) is not designed.
10. **Admin access** has no second factor. Require MFA for ADMIN before launch.

## Reporting

Report security issues to the project owner directly. Do not open a public issue with exploit details.
