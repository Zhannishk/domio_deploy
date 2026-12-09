# DOMIO — Product Requirements

Status: implementation draft. The backend and frontend are written but not yet compiled or tested end to end (see `OPEN_QUESTIONS.md`).

## 1. Problem

Buying a secondhand apartment in Almaty means coordinating a seller, a buyer, often a realtor, a lawyer, an appraiser and a notary, with terms agreed informally and documents exchanged in chats. Buyers cannot tell whether a listing's seller actually has the right to sell. Sellers cannot tell whether a buyer is serious.

DOMIO puts the listing, the offer, the agreed terms, the documents and the professional checks of one transaction in one place, with explicit approval steps.

## 2. Users and roles

| Role | Who | Can self-assign |
|---|---|---|
| BUYER | Person looking to purchase | yes |
| SELLER | Property owner | yes |
| REALTOR | Agent acting for an owner | yes |
| LAWYER, APPRAISER, NOTARY | Professionals | no — granted after admin review |
| ADMIN | DOMIO staff | no |

A user can hold several roles. Role codes are never trusted from the client: registration accepts only self-assignable roles, and professional and admin roles change only through services.

## 3. Core flows

1. **Verify a property claim.** A user claims ownership or representation of a property, attaching evidence. An admin verifies or rejects the claim. Only a verified claim lets the user accept offers and lets a listing show as verified.
2. **Publish a listing.** A seller or realtor creates a listing for a property, adds at least one photo and a description, and submits it. An admin approves it, which makes it public for 60 days.
3. **Make an offer.** A buyer sends a Deal Request with a proposed price. One pending request per buyer per listing is allowed.
4. **Accept or reject.** A seller with authority accepts or rejects. Accepting creates a Deal, sets the listing to UNDER_DEAL, and makes competing requests UNAVAILABLE.
5. **Agree terms.** Both parties approve the same version of terms. Terms are versioned; a new proposal supersedes the pending one.
6. **Work the checklist.** Tasks in seven stages are completed, documents are uploaded and reviewed, and professionals are invited and approved by both parties.
7. **Complete.** Both parties confirm completion once every mandatory task is done. The deal becomes COMPLETED and the listing becomes SOLD.

## 4. Scope in this version

In scope: accounts and roles, property claims, listings with moderation, deal requests, terms versions, deal room, document storage with review, professional marketplace with two-party approval, configurable checklist, in-app and email notifications, admin queues, audit log, subscription plans with manual grants, versioned REST API at `/api/v1/` with OpenAPI.

Out of scope: online payments, SMS and push notifications, Kazakh-language UI, mobile app (planned only, see `mobile/README.md`), automated document verification, notary e-signature.

## 5. Success measures (to be confirmed)

- Share of completed deals with both terms approved before document preparation.
- Median time from accepted request to completion.
- Share of published listings with verified ownership or representation.

## 6. Non-functional requirements

- Money stored as `NUMERIC(14,2)`; timestamps timezone-aware (UTC).
- Private documents never served from a public URL; access by short-lived signed link.
- Every authorization decision made by the backend, not by the frontend.
- Russian UI only at this stage.
