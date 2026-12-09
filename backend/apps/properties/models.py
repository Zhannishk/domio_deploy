from django.conf import settings
from django.db import models

from apps.common.models import UUIDTimestampedModel


class PropertyType(models.TextChoices):
    APARTMENT = "APARTMENT", "Квартира"


class BuildingType(models.TextChoices):
    BRICK = "BRICK", "Кирпичный"
    PANEL = "PANEL", "Панельный"
    MONOLITH = "MONOLITH", "Монолитный"
    OTHER = "OTHER", "Другой"


# DOMIO works in Almaty only. City is fixed, and the district must be one of these.
CITY_ALMATY = "Алматы"
ALMATY_DISTRICTS = [
    ("Алатауский район", "Алатауский район"),
    ("Алмалинский район", "Алмалинский район"),
    ("Ауэзовский район", "Ауэзовский район"),
    ("Бостандыкский район", "Бостандыкский район"),
    ("Жетысуский район", "Жетысуский район"),
    ("Медеуский район", "Медеуский район"),
    ("Наурызбайский район", "Наурызбайский район"),
    ("Турксибский район", "Турксибский район"),
]
MAX_BUILDING_YEAR = 2026


class PropertyCondition(models.TextChoices):
    NEW_RENOVATION = "NEW_RENOVATION", "Ремонт"
    GOOD = "GOOD", "Хорошее"
    NEEDS_RENOVATION = "NEEDS_RENOVATION", "Требует ремонта"
    ROUGH = "ROUGH", "Черновая отделка"


class Property(UUIDTimestampedModel):
    """Physical real estate object. A Listing advertises a Property; one Property may have many Listings over time."""

    property_type = models.CharField(max_length=20, choices=PropertyType.choices, default=PropertyType.APARTMENT)
    country = models.CharField(max_length=60, default="Казахстан")
    city = models.CharField(max_length=80, default=CITY_ALMATY, editable=False)
    district = models.CharField(max_length=120, choices=ALMATY_DISTRICTS)
    address = models.CharField(max_length=255)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    rooms = models.PositiveSmallIntegerField()
    total_area = models.DecimalField(max_digits=7, decimal_places=2)
    living_area = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    kitchen_area = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    floor = models.PositiveSmallIntegerField()
    total_floors = models.PositiveSmallIntegerField()
    building_year = models.PositiveSmallIntegerField(null=True, blank=True)
    building_type = models.CharField(max_length=20, choices=BuildingType.choices, default=BuildingType.OTHER)
    condition = models.CharField(max_length=30, choices=PropertyCondition.choices, default=PropertyCondition.GOOD)

    class Meta:
        verbose_name_plural = "properties"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["city", "district"]),
            models.Index(fields=["rooms"]),
        ]
        constraints = [
            models.CheckConstraint(check=models.Q(floor__gte=1), name="property_floor_positive"),
            models.CheckConstraint(check=models.Q(floor__lte=models.F("total_floors")), name="property_floor_within_building"),
            models.CheckConstraint(check=models.Q(total_area__gt=0), name="property_total_area_positive"),
        ]

    def __str__(self):
        return f"{self.address}, {self.city}"


class OwnershipStatus(models.TextChoices):
    UNVERIFIED = "UNVERIFIED", "Не проверено"
    PENDING = "PENDING", "На проверке"
    VERIFIED = "VERIFIED", "Подтверждено"
    REJECTED = "REJECTED", "Отклонено"


class PropertyOwnership(UUIDTimestampedModel):
    """A claim that a user owns (part of) a Property. Separate from representation and from listing publication."""

    property = models.ForeignKey(Property, on_delete=models.PROTECT, related_name="ownerships")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="property_ownerships")
    share = models.DecimalField(max_digits=5, decimal_places=2, default=100, help_text="Доля в процентах.")
    status = models.CharField(max_length=20, choices=OwnershipStatus.choices, default=OwnershipStatus.UNVERIFIED)
    evidence = models.ForeignKey(
        "documents.Document",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="ownership_claims",
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_comment = models.CharField(max_length=500, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["property", "owner"],
                condition=models.Q(status__in=["UNVERIFIED", "PENDING", "VERIFIED"]),
                name="uniq_active_ownership_claim",
            ),
            models.CheckConstraint(check=models.Q(share__gt=0, share__lte=100), name="ownership_share_range"),
        ]


class RepresentationStatus(models.TextChoices):
    UNVERIFIED = "UNVERIFIED", "Не проверено"
    PENDING = "PENDING", "На проверке"
    VERIFIED = "VERIFIED", "Подтверждено"
    REJECTED = "REJECTED", "Отклонено"


class PropertyRepresentation(UUIDTimestampedModel):
    """Authority of a realtor or representative to act for a property owner. Not granted by publishing."""

    property = models.ForeignKey(Property, on_delete=models.PROTECT, related_name="representations")
    representative = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="property_representations"
    )
    mandate_document = models.ForeignKey(
        "documents.Document",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="representation_claims",
    )
    status = models.CharField(max_length=20, choices=RepresentationStatus.choices, default=RepresentationStatus.UNVERIFIED)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_comment = models.CharField(max_length=500, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["property", "representative"],
                condition=models.Q(status__in=["UNVERIFIED", "PENDING", "VERIFIED"]),
                name="uniq_active_representation_claim",
            ),
        ]
