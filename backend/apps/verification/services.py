"""Manual review of ownership and representation claims. Performed by DOMIO administrators."""

from django.db import transaction
from django.utils import timezone

from apps.audit import services as audit
from apps.common.exceptions import DomainError, InvalidTransitionError, PermissionDeniedError
from apps.listings.models import Listing
from apps.listings.services import refresh_verification_status
from apps.notifications.services import notify
from apps.properties.models import (
    OwnershipStatus,
    PropertyOwnership,
    PropertyRepresentation,
    RepresentationStatus,
)

DECISIONS = {"VERIFIED", "REJECTED"}


def _check_admin(admin):
    if not admin.is_admin_user:
        raise PermissionDeniedError("Требуются права администратора.")
    return admin


def _refresh_listings_for(prop_id, user_id):
    for listing in Listing.objects.filter(property_id=prop_id, publisher_id=user_id):
        refresh_verification_status(listing)


@transaction.atomic
def review_ownership(*, claim_id, admin, decision: str, comment: str = "", ip=None) -> PropertyOwnership:
    _check_admin(admin)
    if decision not in DECISIONS:
        raise DomainError("Недопустимое решение.", code="invalid_decision")
    claim = PropertyOwnership.objects.select_for_update().get(pk=claim_id)
    if claim.status not in (OwnershipStatus.PENDING, OwnershipStatus.UNVERIFIED):
        raise InvalidTransitionError("Заявка уже рассмотрена.")
    if decision == "REJECTED" and not comment.strip():
        raise DomainError("Укажите причину отказа.", code="reason_required")
    # Ownership is confirmed only on the basis of a document, never by a button press alone.
    if decision == "VERIFIED" and claim.evidence_id is None:
        raise DomainError("Нельзя подтвердить право собственности без документа-основания.", code="evidence_required")

    claim.status = decision
    claim.reviewed_by = admin
    claim.reviewed_at = timezone.now()
    claim.review_comment = comment[:500]
    claim.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_comment", "updated_at"])
    _refresh_listings_for(claim.property_id, claim.owner_id)
    audit.record(action=f"ownership.{decision.lower()}", entity_type="property", entity_id=claim.property_id,
                 actor=admin, metadata={"ownership_id": str(claim.pk)}, ip=ip)
    notify(user=claim.owner, kind="other", title="Право собственности рассмотрено",
           body=f"Статус заявки: {decision}.", data={"property_id": str(claim.property_id)})
    return claim


@transaction.atomic
def review_representation(*, claim_id, admin, decision: str, comment: str = "", ip=None) -> PropertyRepresentation:
    _check_admin(admin)
    if decision not in DECISIONS:
        raise DomainError("Недопустимое решение.", code="invalid_decision")
    claim = PropertyRepresentation.objects.select_for_update().get(pk=claim_id)
    if claim.status not in (RepresentationStatus.PENDING, RepresentationStatus.UNVERIFIED):
        raise InvalidTransitionError("Заявка уже рассмотрена.")
    if decision == "REJECTED" and not comment.strip():
        raise DomainError("Укажите причину отказа.", code="reason_required")
    # Representation is confirmed only on the basis of a mandate document.
    if decision == "VERIFIED" and claim.mandate_document_id is None:
        raise DomainError("Нельзя подтвердить полномочия без доверенности или договора.", code="evidence_required")

    claim.status = decision
    claim.reviewed_by = admin
    claim.reviewed_at = timezone.now()
    claim.review_comment = comment[:500]
    claim.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_comment", "updated_at"])
    _refresh_listings_for(claim.property_id, claim.representative_id)
    audit.record(action=f"representation.{decision.lower()}", entity_type="property", entity_id=claim.property_id,
                 actor=admin, metadata={"representation_id": str(claim.pk)}, ip=ip)
    notify(user=claim.representative, kind="other", title="Полномочия представителя рассмотрены",
           body=f"Статус заявки: {decision}.", data={"property_id": str(claim.property_id)})
    return claim


def pending_claims():
    return {
        "ownership": PropertyOwnership.objects.filter(status__in=[OwnershipStatus.PENDING, OwnershipStatus.UNVERIFIED])
        .select_related("property", "owner", "evidence").order_by("created_at"),
        "representation": PropertyRepresentation.objects.filter(
            status__in=[RepresentationStatus.PENDING, RepresentationStatus.UNVERIFIED]
        ).select_related("property", "representative", "mandate_document").order_by("created_at"),
    }
