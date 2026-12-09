import uuid

from django.conf import settings
from django.db import transaction

from apps.audit import services as audit
from apps.common.exceptions import DomainError, InvalidTransitionError, NotFoundError, PermissionDeniedError
from apps.documents.storage import get_storage
from apps.documents.validation import ValidatedUpload
from apps.listings.models import (
    Listing,
    ListingPhoto,
    ListingStatus,
    ModerationStatus,
    PublisherType,
    VerificationStatus,
)
from apps.properties.models import (
    OwnershipStatus,
    Property,
    PropertyOwnership,
    PropertyRepresentation,
    RepresentationStatus,
)

LISTING_LIFETIME_DAYS = 60
EDITABLE_STATUSES = {ListingStatus.DRAFT, ListingStatus.REJECTED, ListingStatus.ACTIVE}
ARCHIVABLE_STATUSES = {ListingStatus.DRAFT, ListingStatus.REJECTED, ListingStatus.ACTIVE, ListingStatus.PENDING_MODERATION}


def compute_verification_status(listing: Listing) -> str:
    """A listing is VERIFIED only when the publisher holds a verified ownership or representation claim.

    The result is stored, and it is never inferred from publication or moderation approval.
    """
    if PropertyOwnership.objects.filter(property=listing.property, owner=listing.publisher,
                                        status=OwnershipStatus.VERIFIED).exists():
        return VerificationStatus.VERIFIED
    if PropertyRepresentation.objects.filter(property=listing.property, representative=listing.publisher,
                                             status=RepresentationStatus.VERIFIED).exists():
        return VerificationStatus.VERIFIED
    if PropertyOwnership.objects.filter(property=listing.property, owner=listing.publisher,
                                        status=OwnershipStatus.PENDING).exists() or \
       PropertyRepresentation.objects.filter(property=listing.property, representative=listing.publisher,
                                             status=RepresentationStatus.PENDING).exists():
        return VerificationStatus.PENDING
    return VerificationStatus.UNVERIFIED


def refresh_verification_status(listing: Listing) -> Listing:
    listing.verification_status = compute_verification_status(listing)
    listing.save(update_fields=["verification_status", "updated_at"])
    return listing


def _assert_publisher(listing: Listing, user):
    if listing.publisher_id != user.pk:
        raise PermissionDeniedError("Редактировать объявление может только его автор.")


@transaction.atomic
def create_listing(*, publisher, property_data: dict, listing_data: dict, ip=None) -> Listing:
    from apps.subscriptions.services import assert_listing_quota

    assert_listing_quota(publisher)
    prop = Property.objects.create(**property_data)
    publisher_type = listing_data["publisher_type"]

    # Publishing records the publisher's CLAIM of authority. The claim starts UNVERIFIED.
    if publisher_type == PublisherType.OWNER:
        PropertyOwnership.objects.create(property=prop, owner=publisher, share=100)
    else:
        PropertyRepresentation.objects.create(property=prop, representative=publisher)

    listing = Listing.objects.create(property=prop, publisher=publisher, **listing_data)
    refresh_verification_status(listing)
    audit.record(action="listing.created", entity_type="listing", entity_id=listing.pk, actor=publisher, ip=ip)
    return listing


@transaction.atomic
def update_listing(*, listing: Listing, user, data: dict, ip=None) -> Listing:
    listing = Listing.objects.select_for_update().get(pk=listing.pk)
    _assert_publisher(listing, user)
    if listing.status not in EDITABLE_STATUSES:
        raise InvalidTransitionError("Это объявление нельзя редактировать в текущем статусе.", code="listing_not_editable")

    # Record exactly which fields changed, so that the moderator can see the edit in the audit history.
    changes = {}
    for key, value in data.items():
        old_value = getattr(listing, key)
        if old_value != value:
            changes[key] = {"old": str(old_value), "new": str(value)}
        setattr(listing, key, value)

    # Editing an ACTIVE listing sends it back to moderation. This is a conservative default; see OPEN_QUESTIONS.
    if listing.status == ListingStatus.ACTIVE:
        listing.status = ListingStatus.PENDING_MODERATION
        listing.moderation_status = ModerationStatus.PENDING
        listing.published_at = None
    listing.save()
    refresh_verification_status(listing)
    audit.record(action="listing.updated", entity_type="listing", entity_id=listing.pk, actor=user,
                 metadata={"changes": changes}, ip=ip)
    return listing


@transaction.atomic
def submit_for_moderation(*, listing: Listing, user, ip=None) -> Listing:
    listing = Listing.objects.select_for_update().get(pk=listing.pk)
    _assert_publisher(listing, user)
    if listing.status not in (ListingStatus.DRAFT, ListingStatus.REJECTED):
        raise InvalidTransitionError("Опубликовать можно черновик или объявление, возвращённое на доработку.")
    if not listing.photos.exists():
        raise DomainError("Добавьте хотя бы одну фотографию.", code="photos_required")
    if not listing.description.strip():
        raise DomainError("Добавьте описание.", code="description_required")

    listing.status = ListingStatus.PENDING_MODERATION
    listing.moderation_status = ModerationStatus.PENDING
    listing.moderation_comment = ""
    listing.save(update_fields=["status", "moderation_status", "moderation_comment", "updated_at"])
    audit.record(action="listing.submitted", entity_type="listing", entity_id=listing.pk, actor=user, ip=ip)
    return listing


@transaction.atomic
def archive_listing(*, listing: Listing, user, ip=None) -> Listing:
    listing = Listing.objects.select_for_update().get(pk=listing.pk)
    _assert_publisher(listing, user)
    if listing.status not in ARCHIVABLE_STATUSES:
        raise InvalidTransitionError("Это объявление нельзя перевести в архив.")
    listing.status = ListingStatus.ARCHIVED
    listing.save(update_fields=["status", "updated_at"])
    audit.record(action="listing.archived", entity_type="listing", entity_id=listing.pk, actor=user, ip=ip)
    return listing


@transaction.atomic
def set_listing_sold_manually(*, listing: Listing, user, ip=None) -> Listing:
    """Only a listing that is not under a deal may be marked sold outside DOMIO. Sales inside DOMIO use complete_deal."""
    listing = Listing.objects.select_for_update().get(pk=listing.pk)
    _assert_publisher(listing, user)
    if listing.status != ListingStatus.ACTIVE:
        raise InvalidTransitionError("Отметить продажу можно только у активного объявления.")
    listing.status = ListingStatus.ARCHIVED
    listing.save(update_fields=["status", "updated_at"])
    audit.record(action="listing.sold_outside", entity_type="listing", entity_id=listing.pk, actor=user, ip=ip)
    return listing


@transaction.atomic
def add_photo(*, listing: Listing, user, upload: ValidatedUpload, ip=None) -> ListingPhoto:
    listing = Listing.objects.select_for_update().get(pk=listing.pk)
    _assert_publisher(listing, user)
    if listing.status not in EDITABLE_STATUSES:
        raise InvalidTransitionError("Фотографии нельзя менять в текущем статусе.")
    count = listing.photos.count()
    if count >= settings.LISTING_MAX_PHOTOS:
        raise DomainError(f"Максимум {settings.LISTING_MAX_PHOTOS} фотографий.", code="too_many_photos")

    key = f"listing-{listing.pk}/{uuid.uuid4()}"
    get_storage().put(key, upload.data, upload.content_type)
    photo = ListingPhoto.objects.create(
        listing=listing,
        storage_key=key,
        original_filename=upload.filename,
        content_type=upload.content_type,
        size_bytes=len(upload.data),
        sha256=upload.sha256,
        position=count,
    )
    audit.record(action="listing.photo_added", entity_type="listing", entity_id=listing.pk, actor=user,
                 metadata={"filename": upload.filename}, ip=ip)
    return photo


@transaction.atomic
def delete_photo(*, photo: ListingPhoto, user, ip=None) -> None:
    listing = Listing.objects.select_for_update().get(pk=photo.listing_id)
    _assert_publisher(listing, user)
    if listing.status not in EDITABLE_STATUSES:
        raise InvalidTransitionError("Фотографии нельзя менять в текущем статусе.")
    key = photo.storage_key
    filename = photo.original_filename
    photo.delete()
    get_storage().delete(key)
    audit.record(action="listing.photo_removed", entity_type="listing", entity_id=listing.pk, actor=user,
                 metadata={"filename": filename}, ip=ip)


def _is_party_to_listing_deal(*, listing, user) -> bool:
    """Buyer, seller or an active professional of a deal on this listing."""
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    from apps.deals.access import deal_access_for
    from apps.deals.models import Deal

    return any(deal_access_for(user=user, deal=deal) for deal in Deal.objects.filter(listing=listing))


def get_visible_listing(*, pk, user, allow_deal_parties: bool = False) -> Listing:
    """Public visibility: ACTIVE and approved. The publisher can always see their own listing.
    With allow_deal_parties, the parties of a deal on this listing can read it too (read only)."""
    try:
        listing = Listing.objects.select_related("property", "publisher").prefetch_related("photos").get(pk=pk)
    except Listing.DoesNotExist as exc:
        raise NotFoundError("Объявление не найдено.", code="listing_not_found") from exc
    if listing.publisher_id == getattr(user, "pk", None) or listing.is_publicly_visible:
        return listing
    if allow_deal_parties and _is_party_to_listing_deal(listing=listing, user=user):
        return listing
    raise NotFoundError("Объявление не найдено.", code="listing_not_found")
