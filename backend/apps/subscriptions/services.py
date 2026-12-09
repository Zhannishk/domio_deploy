from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.audit import services as audit
from apps.common.exceptions import DomainError, InvalidTransitionError, PermissionDeniedError
from apps.listings.models import Listing, ListingStatus
from apps.subscriptions.models import ListingPromotion, SubscriptionPlan, UserSubscription
from apps.subscriptions.payments import get_payment_provider

FREE_PLAN_CODE = "free"


def current_plan_for(user) -> SubscriptionPlan:
    sub = UserSubscription.objects.select_related("plan").filter(
        user=user, status=UserSubscription.Status.ACTIVE
    ).first()
    if sub and (sub.ends_at is None or sub.ends_at > timezone.now()):
        return sub.plan
    return SubscriptionPlan.objects.get_or_create(
        code=FREE_PLAN_CODE, defaults={"name": "Бесплатный", "active_listing_limit": 5, "promotion_allowed": False}
    )[0]


def assert_listing_quota(user) -> None:
    """Called before a listing is created. Counts listings that are still live or in review."""
    plan = current_plan_for(user)
    live = Listing.objects.filter(
        publisher=user,
        status__in=[ListingStatus.DRAFT, ListingStatus.PENDING_MODERATION, ListingStatus.ACTIVE,
                    ListingStatus.UNDER_DEAL, ListingStatus.REJECTED],
    ).count()
    if live >= plan.active_listing_limit:
        raise DomainError(
            f"Достигнут лимит объявлений по тарифу «{plan.name}»: {plan.active_listing_limit}.",
            code="listing_quota_exceeded",
        )


@transaction.atomic
def grant_subscription(*, user, plan: SubscriptionPlan, admin, ends_at=None, ip=None) -> UserSubscription:
    """Manual grant by an administrator. No payment is recorded or implied."""
    if not admin.is_admin_user:
        raise PermissionDeniedError("Требуются права администратора.")
    UserSubscription.objects.filter(user=user, status=UserSubscription.Status.ACTIVE).update(
        status=UserSubscription.Status.CANCELLED
    )
    sub = UserSubscription.objects.create(user=user, plan=plan, starts_at=timezone.now(), ends_at=ends_at, granted_by=admin)
    audit.record(action="subscription.granted_manually", entity_type="user", entity_id=user.pk, actor=admin,
                 metadata={"plan": plan.code}, ip=ip)
    return sub


@transaction.atomic
def grant_promotion(*, listing: Listing, admin, kind: str, days: int, ip=None) -> ListingPromotion:
    """Manual promotion by an administrator, audited. Paid promotions go through checkout instead."""
    if not admin.is_admin_user:
        raise PermissionDeniedError("Требуются права администратора.")
    if listing.status != ListingStatus.ACTIVE:
        raise InvalidTransitionError("Продвигать можно только активное объявление.")
    now = timezone.now()
    promo = ListingPromotion.objects.create(
        listing=listing,
        kind=kind,
        status=ListingPromotion.Status.ACTIVE,
        starts_at=now,
        ends_at=now + timedelta(days=days),
        requested_by=admin,
        granted_by_admin=admin,
    )
    audit.record(action="promotion.granted_manually", entity_type="listing", entity_id=listing.pk, actor=admin,
                 metadata={"kind": kind, "days": days}, ip=ip)
    return promo


def request_paid_promotion(*, listing: Listing, user, kind: str, days: int):
    """Starts a paid promotion. Raises PaymentProviderNotConfigured until a provider is configured."""
    if listing.publisher_id != user.pk:
        raise PermissionDeniedError("Продвигать можно только собственное объявление.")
    if not current_plan_for(user).promotion_allowed:
        raise DomainError("Продвижение недоступно на вашем тарифе.", code="promotion_not_in_plan")
    get_payment_provider()  # raises PaymentProviderNotConfigured
    raise DomainError("Оплата продвижения ещё не реализована.", code="not_implemented")
