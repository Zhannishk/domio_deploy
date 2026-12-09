from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.audit import services as audit
from apps.common.exceptions import DomainError, InvalidTransitionError
from apps.listings.models import Listing, ListingStatus, ModerationStatus
from apps.listings.services import LISTING_LIFETIME_DAYS, refresh_verification_status
from apps.notifications.services import notify
from apps.roles.permissions import IsAdmin  # noqa: F401  (documents the required permission)


def _require_admin(admin):
    if not admin.is_admin_user:
        from apps.common.exceptions import PermissionDeniedError

        raise PermissionDeniedError("Требуются права администратора.")


@transaction.atomic
def approve_listing(*, listing: Listing, admin, comment: str = "", ip=None) -> Listing:
    _require_admin(admin)
    listing = Listing.objects.select_for_update().get(pk=listing.pk)
    if listing.status != ListingStatus.PENDING_MODERATION:
        raise InvalidTransitionError("Объявление не ожидает модерации.")

    now = timezone.now()
    listing.status = ListingStatus.ACTIVE
    listing.moderation_status = ModerationStatus.APPROVED
    listing.moderation_comment = comment[:500]
    listing.published_at = now
    listing.expires_at = now + timedelta(days=LISTING_LIFETIME_DAYS)
    listing.save()
    refresh_verification_status(listing)
    audit.record(action="listing.approved", entity_type="listing", entity_id=listing.pk, actor=admin, ip=ip)
    notify(user=listing.publisher, kind="other", title="Объявление опубликовано",
           body="Ваше объявление прошло модерацию и опубликовано.", data={"listing_id": str(listing.pk)})
    return listing


@transaction.atomic
def reject_listing(*, listing: Listing, admin, comment: str, ip=None) -> Listing:
    _require_admin(admin)
    if not comment.strip():
        raise DomainError("Укажите причину отклонения.", code="reason_required")
    listing = Listing.objects.select_for_update().get(pk=listing.pk)
    if listing.status != ListingStatus.PENDING_MODERATION:
        raise InvalidTransitionError("Объявление не ожидает модерации.")

    listing.status = ListingStatus.REJECTED
    listing.moderation_status = ModerationStatus.REJECTED
    listing.moderation_comment = comment[:500]
    listing.save(update_fields=["status", "moderation_status", "moderation_comment", "updated_at"])
    audit.record(action="listing.rejected", entity_type="listing", entity_id=listing.pk, actor=admin,
                 metadata={"comment": comment[:500]}, ip=ip)
    notify(user=listing.publisher, kind="other", title="Объявление отклонено",
           body=f"Причина: {comment[:200]}", data={"listing_id": str(listing.pk)})
    return listing


def moderation_queue():
    return Listing.objects.filter(status=ListingStatus.PENDING_MODERATION).select_related("property", "publisher").order_by("created_at")
