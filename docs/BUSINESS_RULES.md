# DOMIO — Business Rules

This document describes the rules as implemented. Code is the authority; if this file and the code disagree, fix one of them in the same change. Read this before changing deal, listing, document or professional logic (see `AGENTS.md`).

## 1. Accounts and roles

- Registration creates a user with BUYER. SELLER and REALTOR may be requested at registration. Other roles are refused.
- A user cannot revoke their own ADMIN role.
- ADMIN passes every role check.
- LAWYER, APPRAISER and NOTARY are granted only when an admin verifies a professional profile, and revoked when the profile is REJECTED or SUSPENDED.
- Account suspension sets `is_active` to false and records a reason. A suspended professional profile revokes all of that professional's assignments.

## 2. Properties and ownership

- A Property is a physical object. A Listing advertises a Property. One Property may have several listings over time.
- Ownership and representation are separate claims, each with status UNVERIFIED, PENDING, VERIFIED or REJECTED.
- A user has at most one live claim per property. Uploading more evidence attaches it to the existing claim.
- A VERIFIED claim cannot be changed by its owner.
- Publishing a listing grants no authority. Authority to accept requests comes only from a VERIFIED ownership or representation claim.

## 3. Listings

- Creating a listing creates the listing and its property together, and an UNVERIFIED ownership claim.
- A listing shows as VERIFIED only when its publisher holds a verified ownership or representation claim for that property. Otherwise the UI shows it as not verified.
- Submitting for moderation requires at least one photo and a non-empty description.
- Admin approval sets the listing to ACTIVE, `published_at` to now, and `expires_at` to now + 60 days.
- Editing an ACTIVE listing returns it to moderation.
- Archiving is allowed only from the statuses listed in `ARCHIVABLE_STATUSES`. A listing that is UNDER_DEAL is not archivable.
- The listing quota comes from the user's plan (`active_listing_limit`). The default plan, code `free`, allows 5 live listings.

## 4. Deal Requests (offers)

- A buyer may hold one PENDING_SELLER request per listing (partial unique index).
- Requests expire after `DEAL_REQUEST_TTL_DAYS` (14). The expiry task marks them EXPIRED. Accepting an expired request is refused.
- A buyer cannot request on their own listing, or on a listing that is not ACTIVE.
- Accepting a request:
  1. Locks the listing row.
  2. Checks the request is still pending and not expired.
  3. Checks the accepting user holds authority over the listing (section 2).
  4. Creates the Deal in TERMS_AGREEMENT with terms version 1 at the proposed price.
  5. Sets the listing to UNDER_DEAL.
  6. Sets the other pending requests on the listing to UNAVAILABLE.
- Accepting starts a transaction. It does not mean final agreement to the price. Agreement is recorded by terms approval (section 6).

## 5. Deal lifecycle

Statuses: TERMS_AGREEMENT, DOCUMENT_PREPARATION, PROFESSIONAL_REVIEW, PAYMENT_PROCESS, REGISTRATION, COMPLETED, CANCELLED, DISPUTED.

Allowed transitions. They go through the named transition operation, never a generic PATCH.

| From | To |
|---|---|
| TERMS_AGREEMENT | DOCUMENT_PREPARATION, CANCELLED, DISPUTED |
| DOCUMENT_PREPARATION | PROFESSIONAL_REVIEW, CANCELLED, DISPUTED |
| PROFESSIONAL_REVIEW | DOCUMENT_PREPARATION, PAYMENT_PROCESS, CANCELLED, DISPUTED |
| PAYMENT_PROCESS | REGISTRATION, CANCELLED, DISPUTED |
| REGISTRATION | CANCELLED, DISPUTED |
| DISPUTED | none. Only an admin can resume (to the status it had before) or cancel. |

Rules:
- Moving to DOCUMENT_PREPARATION requires an ACCEPTED terms version.
- Cancelling requires a reason and sets the listing back to ACTIVE.
- COMPLETED is never set through the transition operation. It goes through `confirm_completion()` (section 9).
- Terminal deals (COMPLETED, CANCELLED) accept no further transitions.

## 6. Terms versions

- Terms are never edited in place. Each proposal is a new version with the next `version_number`.
- A new proposal supersedes the pending versions.
- Payment methods: CASH, MORTGAGE, COMBINED. MORTGAGE and COMBINED require mortgage details.
- Vacating date must not be later than the handover date.
- Approval is per version and per user. Both the buyer and the seller must approve the same version. Once both have approved, that version becomes the deal's current terms.
- A rejection by either party sets that version to REJECTED immediately. The deal's status does not change.
- Approvals do not carry over to a new version.

## 7. Deal room access

- The buyer and the seller of a deal can read it.
- An ACTIVE professional assignment gives that professional read access. Assignments are checked last when resolving access.
- An admin can read any deal.

## 8. Checklist

- Seven stages: TERMS_AGREEMENT, DOCUMENT_COLLECTION, PROPERTY_VERIFICATION, PROFESSIONAL_REVIEW, PAYMENT_PREPARATION, REGISTRATION, COMPLETION.
- Base tasks are created with the deal. Financing tasks are appended when the terms use MORTGAGE or COMBINED.
- A stage is complete when every mandatory task in it is DONE.
- Tasks can be created by the buyer, the seller or an admin, and only on a non-terminal deal. Professionals cannot create tasks.
- Optional tasks do not block completion.

## 9. Completion

`confirm_completion()` succeeds only when all of these hold:
- The deal is in REGISTRATION.
- No mandatory task is open.
- Every stage is complete.
- The confirming user has not already confirmed.

When both parties have confirmed and no blockers remain, the deal becomes COMPLETED and the listing becomes SOLD. The response lists blockers by code, so the UI can show what remains.

## 10. Documents

- Categories: SELLER_DOCUMENT, BUYER_DOCUMENT, PROPERTY_DOCUMENT, AGREEMENT, PROFESSIONAL_DOCUMENT, FINAL_DOCUMENT. Each has its own upload rules (`_UPLOAD_RULES`).
- Each upload creates a new version. Earlier versions are never overwritten.
- A new version resets the review status to PENDING.
- A reviewer cannot review a document they uploaded.
- Review statuses: PENDING, APPROVED, REJECTED, NEEDS_CHANGES.
- Downloads use short-lived signed links, and each issue is audited.
- A user who cannot read a document gets 404, not 403, so existence is not revealed.

## 11. Professionals

- A profile starts as PENDING. Editing a VERIFIED profile returns it to PENDING.
- Admin review sets VERIFIED (grants the role), REJECTED or SUSPENDED (revokes the role and the active assignments).
- Only a VERIFIED professional can be invited to a deal.
- A deal party sends the invitation. The professional accepts or declines. Accepting creates an assignment in PENDING_APPROVAL.
- An assignment becomes ACTIVE only when both the buyer and the seller have approved it.
- Revoking keeps the record. A new invitation after revocation is allowed; the earlier open invitation is CANCELLED.

## 12. Payments

- No payment is simulated. `PaymentProviderNotConfigured` is raised until a provider is configured. Checkout and paid promotion return HTTP 503.
- Admin-granted subscriptions and promotions are manual and audited. They involve no money movement.

## 13. Notifications

- Notifications are created with `notify()` and dispatched with `transaction.on_commit`. A rolled-back action sends nothing.
- In-app notifications are always stored. Email goes through an outbox (`EmailDelivery`) with retries and delivery status.
- SMS and push are not implemented.

## 14. Audit

- Status-changing, money-relevant and authorization-relevant actions write an `AuditLog` row. The table is append-only.
