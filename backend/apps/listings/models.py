import builtins

from django.conf import settings
from django.db import models

from apps.common.models import UUIDTimestampedModel


class PublisherType(models.TextChoices):
    OWNER = "OWNER", "Собственник"
    REALTOR = "REALTOR", "Риелтор"
    REPRESENTATIVE = "REPRESENTATIVE", "Представитель"


class VerificationStatus(models.TextChoices):
    UNVERIFIED = "UNVERIFIED", "Не подтверждено"
    PENDING = "PENDING", "На проверке"
    VERIFIED = "VERIFIED", "Подтверждено"
    REJECTED = "REJECTED", "Отклонено"


class ListingStatus(models.TextChoices):
    DRAFT = "DRAFT", "Черновик"
    PENDING_MODERATION = "PENDING_MODERATION", "На модерации"
    ACTIVE = "ACTIVE", "Активно"
    UNDER_DEAL = "UNDER_DEAL", "В сделке"
    SOLD = "SOLD", "Продано"
    ARCHIVED = "ARCHIVED", "В архиве"
    REJECTED = "REJECTED", "Отклонено модерацией"


class ModerationStatus(models.TextChoices):
    NOT_SUBMITTED = "NOT_SUBMITTED", "Не отправлено"
    PENDING = "PENDING", "Ожидает"
    APPROVED = "APPROVED", "Одобрено"
    REJECTED = "REJECTED", "Отклонено"


class Currency(models.TextChoices):
    KZT = "KZT", "Тенге"
    USD = "USD", "Доллар США"


class Listing(UUIDTimestampedModel):
    """A specific advertisement for a Property. Publishing grants no authority to accept offers by itself."""

    property = models.ForeignKey("properties.Property", on_delete=models.PROTECT, related_name="listings")
    publisher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="listings")
    publisher_type = models.CharField(max_length=20, choices=PublisherType.choices)
    contact_person = models.CharField(max_length=150)
    contact_phone = models.CharField(max_length=20)
    price = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, choices=Currency.choices, default=Currency.KZT)
    description = models.TextField(max_length=5000)
    status = models.CharField(max_length=30, choices=ListingStatus.choices, default=ListingStatus.DRAFT, db_index=True)
    verification_status = models.CharField(
        max_length=20, choices=VerificationStatus.choices, default=VerificationStatus.UNVERIFIED
    )
    moderation_status = models.CharField(
        max_length=20, choices=ModerationStatus.choices, default=ModerationStatus.NOT_SUBMITTED
    )
    moderation_comment = models.CharField(max_length=500, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]
        indexes = [
            models.Index(fields=["status", "moderation_status", "-published_at"]),
            models.Index(fields=["price"]),
        ]
        constraints = [
            models.CheckConstraint(check=models.Q(price__gt=0), name="listing_price_positive"),
        ]

    def __str__(self):
        return f"{self.property} — {self.price} {self.currency}"

    # The class has a field named `property`, which shadows the built-in decorator here.
    @builtins.property
    def is_publicly_visible(self) -> bool:
        return self.status == ListingStatus.ACTIVE and self.moderation_status == ModerationStatus.APPROVED


class ListingPhoto(UUIDTimestampedModel):
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="photos")
    storage_key = models.CharField(max_length=512, unique=True)
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    size_bytes = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "created_at"]
