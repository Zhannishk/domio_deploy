# DOMIO — API specification

Base path: `/api/v1/`. Machine-readable schema: `/api/v1/schema/` (OpenAPI 3, drf-spectacular). Interactive docs: `/api/v1/docs/`.

This file lists endpoints and their contracts. Keep it in sync with the URL configuration when an endpoint changes (`AGENTS.md`).

## Conventions

- Authentication: `Authorization: Bearer <access>`. Access tokens last 15 minutes; refresh tokens 7 days and are blacklisted after rotation.
- Errors: `{"error": {"code": "...", "message": "...", "details": ...}}`. Validation errors use `code: "validation_error"` and `details` keyed by field.
- Lists: paginated by default with `{count, next, previous, results}`; `page_size` up to 100. Some lists are unpaginated (noted below).
- Identifiers: UUID strings.
- Money: decimal strings with two places. Timestamps: ISO 8601 UTC.
- Permission failures: 403 with a code. Objects the caller cannot read: 404.
- Status changes never happen through generic PATCH. Use the named action endpoints.
- Payment endpoints return 503 `payment_provider_not_configured` until a provider exists.

## Auth and users

| Method | Path | Notes |
|---|---|---|
| POST | `/auth/register/` | Body: `email`, `password`, `full_name`, `roles` (subset of BUYER, SELLER, REALTOR). |
| POST | `/auth/login/` | Returns access and refresh tokens. |
| POST | `/auth/refresh/` | Rotates the refresh token. |
| POST | `/auth/logout/` | Blacklists the refresh token. |
| GET | `/auth/me/` | Current user with `roles`. |
| GET, PATCH | `/users/me/` | Profile fields only. |
| GET | `/roles/` | Public list of role codes. |

## Properties and claims

| Method | Path | Notes |
|---|---|---|
| GET | `/properties/{id}/` | Property and the caller's claims. |
| POST | `/properties/{id}/ownership-claims/` | Multipart evidence attaches to the caller's existing claim if one exists. |
| POST | `/properties/{id}/representation-claims/` | Same pattern for representation. |
| POST | `/properties/{id}/documents/` | Property document upload (evidence). |

## Listings

| Method | Path | Notes |
|---|---|---|
| GET | `/listings/` | Public catalog. Only ACTIVE and APPROVED listings. Filters: `city`, `district`, `rooms`, `price_min`, `price_max`, `area_min`, `area_max`, `floor`, `verified_only`, `q`, `ordering` (`price`, `-published_at`). |
| POST | `/listings/create/` | Body: `publisher_type`, `contact_person`, `contact_phone`, `price`, `currency`, `description`, `property{...}`. Enforces the plan quota. |
| GET | `/listings/mine/` | Caller's listings. |
| GET | `/listings/{id}/` | Public if ACTIVE. Owners see their own listing in any status. `is_owner` included. |
| PATCH | `/listings/{id}/` | Owner. Fields: `price`, `currency`, `description`, `contact_person`, `contact_phone`. ACTIVE listings return to moderation. |
| POST | `/listings/{id}/submit/` | Requires a photo and a description. |
| POST | `/listings/{id}/archive/` | Owner. Only from archivable statuses. |
| POST | `/listings/{id}/sold-outside/` | Owner marks the listing sold outside DOMIO. |
| POST | `/listings/{id}/photos/` | Multipart `file`. JPEG, PNG or WebP. |
| DELETE | `/listings/{id}/photos/{photo_id}/` | Owner. |
| GET | `/listings/{id}/property/` | Property preview. |

Listing responses never include storage keys. Photo `url` values are short-lived signed links.

## Offers (Deal Requests)

| Method | Path | Notes |
|---|---|---|
| POST | `/listings/{id}/offers/` | Buyer. Body: `proposed_price`, `message`. 400 if the buyer already has a pending request, or owns the listing. |
| GET | `/offers/mine/` | Buyer's requests. |
| GET | `/offers/received/` | Requests on listings the caller may sell. |
| POST | `/offers/{id}/withdraw/` | Buyer, while pending. |
| POST | `/offers/{id}/accept/` | Seller with authority. Returns the created Deal (201). Expired or non-pending requests are refused. |
| POST | `/offers/{id}/reject/` | Body: `reason` (optional). |

## Deals

| Method | Path | Notes |
|---|---|---|
| GET | `/deals/` | Caller's deals (buyer, seller, or assigned professional). Paginated. |
| GET | `/deals/{id}/` | Deal with `current_terms` and `participants`. |
| POST | `/deals/{id}/transition/` | Body: `status`, `reason` (required for CANCELLED). Allowed transitions in BUSINESS_RULES §5. COMPLETED is refused here (`use_complete_endpoint`). |
| POST | `/deals/{id}/dispute/resume/` | Admin only. |
| POST | `/deals/{id}/dispute/cancel/` | Admin only. Body: `reason`. |
| GET | `/deals/{id}/completion/` | `{blockers: [...], stages: {stage: bool}}`. |
| POST | `/deals/{id}/completion/confirm/` | Both parties confirm. Returns `{status, blockers, deal}`. |
| GET | `/deals/{id}/participants/` | Unpaginated. |
| GET | `/deals/{id}/activity/` | Paginated, append-only. |

## Terms

| Method | Path | Notes |
|---|---|---|
| GET | `/deals/{id}/terms/` | Unpaginated list of versions with status. |
| POST | `/deals/{id}/terms/` | Propose a new version. Body: `price`, `currency`, `payment_method`, `payment_conditions`, `deposit_conditions`, `mortgage_details`, `handover_date`, `vacating_date`, `included_items`, `additional_conditions`. Supersedes pending versions. |
| POST | `/deals/{id}/terms/{terms_id}/approval/` | Body: `approved` (bool), `comment`. Both parties must approve the same version. |

## Tasks and comments

| Method | Path | Notes |
|---|---|---|
| GET | `/deals/{id}/tasks/` | Unpaginated. |
| POST | `/deals/{id}/tasks/` | Buyer, seller or admin. Body: `stage`, `title`, `mandatory`, `due_date`, `assigned_to`. |
| POST | `/deals/{id}/tasks/{task_id}/complete/` | Marks the task DONE. |
| GET, POST | `/deals/{id}/comments/` | POST body: `body` (max 2000), optional `task`, `terms`, `document`. |

## Documents

| Method | Path | Notes |
|---|---|---|
| GET | `/deals/{id}/documents/` | Unpaginated. Documents the caller may read. |
| POST | `/deals/{id}/documents/` | Multipart: `file`, `category`, `title`. Category rules apply. |
| GET | `/documents/{id}/` | Document with versions. 404 if not readable. |
| POST | `/documents/{id}/versions/` | New version. Resets review to PENDING. |
| POST | `/documents/{id}/review/` | Body: `status` (APPROVED, REJECTED, NEEDS_CHANGES), `comment`. Not for the uploader. |
| POST | `/documents/{id}/versions/{version_id}/download-link/` | Returns `{url}`, a short-lived signed link. Audited. |
| GET | `/files/signed/` | Development storage only. Serves a file for a valid signed token. |

## Professionals

| Method | Path | Notes |
|---|---|---|
| GET | `/professionals/` | Public. Verified professionals only. Unpaginated. |
| GET | `/professionals/{id}/` | Public. Verified only. |
| GET, PUT | `/professionals/me/` | Own profile. Verification status is read-only here. GET returns `{"detail": null}` if none exists. |
| POST | `/professionals/me/qualification-documents/` | Multipart upload. |
| GET | `/professionals/invitations/mine/` | Invitations addressed to the caller. |
| POST | `/professionals/invitations/{id}/respond/` | Body: `accept` (bool). |
| GET | `/professionals/assignments/mine/` | Caller's assignments. |
| GET | `/deals/{id}/invitations/` | Deal parties. |
| POST | `/deals/{id}/invitations/create/` | Deal party. Body: `professional_id`, `message`. Professional must be VERIFIED. |
| GET | `/deals/{id}/assignments/` | Deal parties. |
| POST | `/assignments/{id}/approve/` | Buyer or seller. Becomes ACTIVE when both approve. |
| POST | `/assignments/{id}/revoke/` | Deal party. |

## Notifications

| Method | Path | Notes |
|---|---|---|
| GET | `/notifications/` | Paginated, newest first. |
| GET | `/notifications/unread-count/` | `{count}`. |
| POST | `/notifications/{id}/read/` | |
| POST | `/notifications/read-all/` | |

## Subscriptions and promotions

| Method | Path | Notes |
|---|---|---|
| GET | `/subscriptions/plans/` | Public active plans. |
| GET | `/subscriptions/me/` | Current subscription. |
| POST | `/subscriptions/checkout/` | 503 until a provider is configured. |
| POST | `/listings/{id}/promotions/` | 503 until a provider is configured. |
| POST | `/payments/webhook/` | Public. Returns 503 until a provider is configured. Signature verification is required before any state change (see SECURITY). |

## Admin API (`/admin-api/`, ADMIN only)

| Method | Path | Notes |
|---|---|---|
| GET | `/admin-api/users/` | User list. |
| POST | `/admin-api/users/{id}/roles/` | Grant or revoke a role. |
| POST | `/admin-api/users/{id}/status/` | Suspend or reactivate with a reason. |
| GET | `/admin-api/deals/` | Deal overview. |
| GET | `/admin-api/deals/counts/` | Counts by status. |
| GET | `/admin-api/moderation/listings/` | Moderation queue. Paginated. |
| POST | `/admin-api/moderation/listings/{id}/approve/` | Body: `comment` (optional). |
| POST | `/admin-api/moderation/listings/{id}/reject/` | Body: `comment` (required by the UI, optional for the API). |
| GET | `/verification/queue/` | Pending ownership and representation claims. |
| POST | `/verification/ownership/{id}/decision/` | Body: `decision`, `comment`. |
| POST | `/verification/representation/{id}/decision/` | Body: `decision`, `comment`. |
| GET | `/admin-api/professionals/pending/` | Profiles awaiting review. |
| POST | `/admin-api/professionals/{id}/review/` | Body: `status` (VERIFIED, REJECTED, SUSPENDED), `reason`. |
| GET | `/admin-api/audit-logs/` | Audit log, filterable. |
| GET, POST | `/admin-api/subscription-plans/` | Plan list and create. |
| POST | `/admin-api/users/{id}/subscription/` | Manual subscription grant. |
| POST | `/admin-api/listings/{id}/promotions/` | Manual promotion grant. |

## Known contract gaps

- Several decision and review bodies above are described from the serializers; verify field names against the generated OpenAPI schema before building clients on them.
- `accept` on a request whose id does not exist currently returns a server error instead of 404 (tracked in OPEN_QUESTIONS).
