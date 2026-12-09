from django.conf import settings
from django.db import models

from apps.common.models import UUIDTimestampedModel


class SubscriptionPlan(UUIDTimestampedModel):
    code = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    currency = models.CharField(max_length=3, default="KZT")
    active_listing_limit = models.PositiveSmallIntegerField(default=5)
    promotion_allowed = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["price"]

    def __str__(self):
        return self.name


class UserSubscription(UUIDTimestampedModel):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Активна"
        EXPIRED = "EXPIRED", "Истекла"
        CANCELLED = "CANCELLED", "Отменена"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="subscriptions")
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
        help_text="Администратор, выдавший подписку вручную. Оплата при этом не фиксируется.",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(status="ACTIVE"),
                name="one_active_subscription_per_user",
            ),
        ]


class PromotionKind(models.TextChoices):
    TOP = "TOP", "Поднятие в выдаче"
    HIGHLIGHT = "HIGHLIGHT", "Выделение"


class ListingPromotion(UUIDTimestampedModel):
    class Status(models.TextChoices):
        PENDING_PAYMENT = "PENDING_PAYMENT", "Ожидает оплаты"
        ACTIVE = "ACTIVE", "Активно"
        EXPIRED = "EXPIRED", "Истекло"
        CANCELLED = "CANCELLED", "Отменено"

    listing = models.ForeignKey("listings.Listing", on_delete=models.PROTECT, related_name="promotions")
    kind = models.CharField(max_length=20, choices=PromotionKind.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING_PAYMENT)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    granted_by_admin = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )


class PaymentRecord(UUIDTimestampedModel):
    """Record of a payment attempt. Status changes only from a verified provider callback."""

    class Status(models.TextChoices):
        CREATED = "CREATED", "Создан"
        PENDING = "PENDING", "Ожидает"
        SUCCEEDED = "SUCCEEDED", "Оплачен"
        FAILED = "FAILED", "Ошибка"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="payments")
    purpose = models.CharField(max_length=60)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="KZT")
    provider = models.CharField(max_length=40, blank=True)
    provider_reference = models.CharField(max_length=120, blank=True, unique=True, null=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.CREATED)
    metadata = models.JSONField(default=dict, blank=True)
