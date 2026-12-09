# DOMIO — Entity model

Primary keys are UUIDs. Money is `NUMERIC(14,2)` (plan prices are `NUMERIC(12,2)`). Timestamps are timezone-aware. Names are the Django model names. Field lists are the main fields, not every column.

## Accounts and roles

```
User (email unique, full_name, phone, is_active [false = suspended], suspended_reason,
      is_staff, date_joined)
  │ 1..* UserRole (unique per user + role) ──► Role (code: BUYER, SELLER, REALTOR, LAWYER, APPRAISER, NOTARY, ADMIN)
                                                   └─ Permission (many-to-many)
```

## Properties

```
Property (property_type, country, city, district, address, latitude, longitude,
          rooms, total_area, living_area, kitchen_area, floor, total_floors,
          building_year, building_type, condition)
  ├─ 0..* PropertyOwnership (user, status UNVERIFIED|PENDING|VERIFIED|REJECTED, reviewed_by, reviewed_at)
  └─ 0..* PropertyRepresentation (user, status UNVERIFIED|PENDING|VERIFIED|REJECTED, reviewed_by, reviewed_at)
```
One live claim per (user, property). A VERIFIED claim cannot be changed by its owner.

## Listings

```
Listing (property FK, publisher FK user, publisher_type OWNER|REALTOR|REPRESENTATIVE,
         contact_person, contact_phone, price, currency KZT|USD, description,
         status DRAFT|PENDING_MODERATION|ACTIVE|UNDER_DEAL|SOLD|ARCHIVED|REJECTED,
         verification_status UNVERIFIED|PENDING|VERIFIED|REJECTED,
         moderation_status NOT_SUBMITTED|PENDING|APPROVED|REJECTED, moderation_comment,
         published_at, expires_at)
  └─ 0..* ListingPhoto (storage_key, original_filename, position)
```

## Deal requests and deals

```
DealRequest (listing FK, buyer FK, proposed_price, message,
             status PENDING_SELLER|ACCEPTED|REJECTED|WITHDRAWN|EXPIRED|UNAVAILABLE,
             expires_at, responded_at, deal FK? [SET NULL])
  partial unique: one PENDING_SELLER per (buyer, listing)

Deal (listing FK, buyer FK, seller FK, status, status_before_dispute,
      current_terms FK? ──► DealTermsVersion, cancel_reason, dispute_reason,
      completed_at, cancelled_at)
  partial unique: one non-terminal deal per listing
  check: buyer ≠ seller
  ├─ 1..* DealParticipant (user, role BUYER|SELLER|PROFESSIONAL)
  ├─ 0..* DealTermsVersion (version_number, status PENDING|ACCEPTED|REJECTED|SUPERSEDED,
  │                          price, currency, payment_method CASH|MORTGAGE|COMBINED,
  │                          payment_conditions, deposit_conditions, mortgage_details,
  │                          handover_date, vacating_date, included_items, additional_conditions,
  │                          created_by)
  │     └─ 0..* DealTermsApproval (user, participant_role, approved, comment)
  │          unique per (terms, user)
  ├─ 0..* DealTask (stage, title, mandatory, status, assigned_to, due_date,
  │                  completed_at, completed_by, reminder_sent_at)
  ├─ 0..* DealCompletionConfirmation (user, role)
  ├─ 0..* DealActivity (action, payload, actor) — append-only log
  └─ 0..* DealComment (body, author, task?, terms?, document?)
```

## Documents

```
Document (deal FK? | property FK?, category, title, uploaded_by, review_status,
          reviewed_by, reviewed_at, review_comment)
  └─ 1..* DocumentVersion (version_number, storage_key unique, original_filename,
                            content_type, sha256, uploaded_by)
```

## Professionals

```
ProfessionalProfile (user, category LAWYER|APPRAISER|NOTARY, display_name, specializations,
                     description, experience_years, city, contact_phone, contact_email,
                     status PENDING|VERIFIED|REJECTED|SUSPENDED, status_reason)
  ├─ 0..* ProfessionalQualificationDocument
  ├─ 0..* ProfessionalInvitation (deal FK, status SENT|ACCEPTED|DECLINED|CANCELLED)
  │        partial unique: one open invitation per (deal, professional)
  └─ 0..* ProfessionalAssignment (deal FK, status PENDING_APPROVAL|ACTIVE|REVOKED,
                                    buyer_approved_at, seller_approved_at, activated_at, revoked_at)
           partial unique: one live assignment per (deal, professional)
```

## Notifications, subscriptions, audit

```
Notification (recipient FK user, kind, title, body, data, read_at)
EmailDelivery (notification FK, to_email, status QUEUED|SENT|FAILED, last_error, sent_at)   -- outbox

SubscriptionPlan (code unique, name, price, currency, active_listing_limit [default 5],
                  promotion_allowed, is_active)              -- free plan code: "free"
UserSubscription (user, plan, status, starts_at, ends_at, granted_by)   -- one active per user
ListingPromotion (listing, kind, status, starts_at, ends_at, requested_by, granted_by_admin)
PaymentRecord (user, purpose, amount, currency, provider, provider_reference unique?, status, metadata)

AuditLog (actor FK?, action, entity_type, entity_id, metadata)   -- append-only
```

## Relationships to keep in mind

- A Listing always belongs to one Property. The listing edit endpoint does not change property characteristics.
- A Deal references a Listing. The listing status follows the deal: UNDER_DEAL while open, SOLD on completion, ACTIVE on cancellation.
- Authority to accept requests comes from a VERIFIED PropertyOwnership or PropertyRepresentation, not from `Listing.publisher`.
