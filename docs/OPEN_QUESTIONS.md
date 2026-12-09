# DOMIO — Open questions and assumptions

Each item states the conservative default the code uses today. Change a default only with a documented decision here and a matching code change.

## Product decisions

1. **Listing verification.** Default: a listing shows as VERIFIED only with a VERIFIED ownership or representation claim. Unverified listings can still be published after moderation, marked as not verified.
2. **Editing an ACTIVE listing.** Default: it returns to moderation, so buyers never see changed content that was not reviewed.
3. **Listing expiry.** Default: 60 days after approval. No renewal flow yet.
4. **Free plan quota.** Default: 5 live listings (`active_listing_limit`, plan code `free`). Price and paid tiers are not defined.
5. **Seller authority.** Default: accepting a request requires a VERIFIED ownership or representation claim. Publisher type alone is not enough.
6. **Cancelling a deal.** Default: the listing returns to ACTIVE. Other requests stay UNAVAILABLE rather than reopening, so buyers are not surprised by a listing that goes back and forth. Revisit if sellers want competing requests back.
7. **Professional review.** Default: optional. A deal can proceed without a professional; PROFESSIONAL_REVIEW is a stage, not a gate, unless a deal's checklist says otherwise.
8. **Mortgage terms.** Default: MORTGAGE and COMBINED require free-text mortgage details. No bank integration.
9. **Payments.** Not implemented. Checkout and promotions return 503. Escrow and payment flows need legal and product review before design.
10. **Deal Request expiry.** Default: 14 days.
11. **Disputes.** Default: any party can move a deal to DISPUTED; only an admin resumes or cancels. The admin's process for deciding disputes is not defined.
12. **Completion.** Default: both parties must confirm, with no open mandatory tasks, all stages complete, and the deal in REGISTRATION.

## Open technical issues

1. **Migrations are not committed.** The compose command generates them at start. Commit them before any shared environment.
2. **`accept` with an unknown request id** raises a `DoesNotExist` that becomes a 500. Should return 404 `offer_not_found`.
3. **Webhook 501 branch is unreachable.** `PaymentWebhookView` calls `get_payment_provider()` first, which raises 503 when no provider is configured. Decide the behaviour when a provider exists and remove the dead branch.
4. **Listing ownership claim may create both an ownership and a representation row** for different publisher types. Confirm the intended rule and add a test.
5. **Professionals views use some inline imports.** Move them to module level after the first review pass.
6. **Frontend has not been typechecked or built.** Run `tsc --noEmit` and `next build` before trusting the pages.
7. **Notification delivery in tests.** Confirm that tests run with `CELERY_TASK_ALWAYS_EAGER` and that email is captured.
8. **Russian text outside `src/i18n/`**: BFF route error messages, `api-client.ts` fallback, a few comments. Move to i18n.
9. **Kazakh UI** is not started; the strings structure supports adding a second locale file.

## Items to confirm with the product owner

- Whether one buyer may hold offers on several listings at once (current code: yes; one pending per listing).
- Whether realtors may accept offers on behalf of owners without a representation claim (current code: no).
- Whether the 60-day listing lifetime and the free quota match the business model.
- Which legal document types the platform must hold for each stage.
