from django.db import transaction

from apps.audit import services as audit
from apps.common.exceptions import ConflictError, PermissionDeniedError
from apps.documents.models import Document
from apps.properties.models import (
    OwnershipStatus,
    PropertyOwnership,
    PropertyRepresentation,
    RepresentationStatus,
)


def _refresh_listings_of_claimant(prop, user):
    """Show the new claim state (PENDING, UNVERIFIED) on the user's listings for this property right away."""
    from apps.listings.models import Listing
    from apps.listings.services import refresh_verification_status

    for listing in Listing.objects.filter(property=prop, publisher=user):
        refresh_verification_status(listing)


@transaction.atomic
def claim_ownership(*, prop, user, share, evidence: Document | None, ip=None) -> PropertyOwnership:
    """Create or update the user's ownership claim on this property.

    Publishing a listing creates an UNVERIFIED claim, so evidence is attached to that claim
    rather than creating a duplicate. A VERIFIED claim cannot be changed here.
    """
    claim = (
        PropertyOwnership.objects.select_for_update()
        .filter(property=prop, owner=user)
        .exclude(status=OwnershipStatus.REJECTED)
        .first()
    )
    if claim and claim.status == OwnershipStatus.VERIFIED:
        raise ConflictError("Право собственности уже подтверждено.", code="ownership_verified")

    if claim is None:
        claim = PropertyOwnership(property=prop, owner=user)
    claim.share = share
    if evidence is not None:
        claim.evidence = evidence
        claim.status = OwnershipStatus.PENDING
    elif claim.status == OwnershipStatus.REJECTED or claim.pk is None:
        claim.status = OwnershipStatus.UNVERIFIED
    claim.save()
    _refresh_listings_of_claimant(prop, user)
    audit.record(action="ownership.claimed", entity_type="property", entity_id=prop.pk, actor=user,
                 metadata={"ownership_id": str(claim.pk)}, ip=ip)
    return claim


@transaction.atomic
def claim_representation(*, prop, user, mandate: Document | None, ip=None) -> PropertyRepresentation:
    claim = (
        PropertyRepresentation.objects.select_for_update()
        .filter(property=prop, representative=user)
        .exclude(status=RepresentationStatus.REJECTED)
        .first()
    )
    if claim and claim.status == RepresentationStatus.VERIFIED:
        raise ConflictError("Полномочия уже подтверждены.", code="representation_verified")

    if claim is None:
        claim = PropertyRepresentation(property=prop, representative=user)
    if mandate is not None:
        claim.mandate_document = mandate
        claim.status = RepresentationStatus.PENDING
    elif claim.pk is None:
        claim.status = RepresentationStatus.UNVERIFIED
    claim.save()
    _refresh_listings_of_claimant(prop, user)
    audit.record(action="representation.claimed", entity_type="property", entity_id=prop.pk, actor=user,
                 metadata={"representation_id": str(claim.pk)}, ip=ip)
    return claim


def ensure_property_editor(*, prop, user):
    """Only a verified owner or verified representative may modify the physical property record."""
    is_owner = PropertyOwnership.objects.filter(
        property=prop, owner=user, status=OwnershipStatus.VERIFIED
    ).exists()
    is_rep = PropertyRepresentation.objects.filter(
        property=prop, representative=user, status=RepresentationStatus.VERIFIED
    ).exists()
    if not (is_owner or is_rep):
        raise PermissionDeniedError("Редактировать объект может только подтверждённый владелец или представитель.")
