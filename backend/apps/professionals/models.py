from django.conf import settings
from django.db import models

from apps.common.models import UUIDTimestampedModel
from apps.roles.models import RoleCode


class ProfessionalCategory(models.TextChoices):
    LAWYER = RoleCode.LAWYER, "Юрист"
    APPRAISER = RoleCode.APPRAISER, "Оценщик"
    NOTARY = RoleCode.NOTARY, "Нотариус"


class ProfessionalStatus(models.TextChoices):
    PENDING = "PENDING", "На проверке"
    VERIFIED = "VERIFIED", "Подтверждён"
    REJECTED = "REJECTED", "Отклонён"
    SUSPENDED = "SUSPENDED", "Приостановлен"


class ProfessionalProfile(UUIDTimestampedModel):
    """Public marketplace profile. Verification is manual and performed by DOMIO administrators."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="professional_profile")
    category = models.CharField(max_length=20, choices=ProfessionalCategory.choices)
    display_name = models.CharField(max_length=150)
    specializations = models.CharField(max_length=300, blank=True, help_text="Через запятую.")
    description = models.TextField(max_length=3000, blank=True)
    experience_years = models.PositiveSmallIntegerField(default=0)
    city = models.CharField(max_length=80, default="Алматы")
    contact_phone = models.CharField(max_length=20, blank=True)
    contact_email = models.EmailField(blank=True)
    status = models.CharField(max_length=20, choices=ProfessionalStatus.choices, default=ProfessionalStatus.PENDING, db_index=True)
    status_reason = models.CharField(max_length=500, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["display_name"]

    def __str__(self):
        return self.display_name


class ProfessionalQualificationDocument(UUIDTimestampedModel):
    """Qualification evidence (licence, diploma). Private storage. Visible to administrators only."""

    profile = models.ForeignKey(ProfessionalProfile, on_delete=models.CASCADE, related_name="qualification_documents")
    storage_key = models.CharField(max_length=512, unique=True)
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    size_bytes = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)


class InvitationStatus(models.TextChoices):
    SENT = "SENT", "Отправлено"
    ACCEPTED = "ACCEPTED", "Принято"
    DECLINED = "DECLINED", "Отклонено"
    CANCELLED = "CANCELLED", "Отменено"


class ProfessionalInvitation(UUIDTimestampedModel):
    deal = models.ForeignKey("deals.Deal", on_delete=models.PROTECT, related_name="professional_invitations")
    professional = models.ForeignKey(ProfessionalProfile, on_delete=models.PROTECT, related_name="invitations")
    invited_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    message = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=20, choices=InvitationStatus.choices, default=InvitationStatus.SENT)
    responded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["deal", "professional"],
                condition=models.Q(status__in=["SENT", "ACCEPTED"]),
                name="uniq_open_invitation_per_professional",
            ),
        ]


class AssignmentStatus(models.TextChoices):
    PENDING_APPROVAL = "PENDING_APPROVAL", "Ожидает одобрения сторон"
    ACTIVE = "ACTIVE", "Активен"
    REVOKED = "REVOKED", "Отозван"


class ProfessionalAssignment(UUIDTimestampedModel):
    """Access grant for a professional inside one deal. Becomes ACTIVE only after both parties approve.

    Revocation keeps the row, so the history of the professional's work stays available.
    """

    deal = models.ForeignKey(
        "deals.Deal", on_delete=models.PROTECT, related_name="professional_assignments"
    )
    professional = models.ForeignKey(ProfessionalProfile, on_delete=models.PROTECT, related_name="assignments")
    invitation = models.OneToOneField(ProfessionalInvitation, on_delete=models.PROTECT, related_name="assignment")
    status = models.CharField(max_length=30, choices=AssignmentStatus.choices, default=AssignmentStatus.PENDING_APPROVAL)
    buyer_approved_at = models.DateTimeField(null=True, blank=True)
    seller_approved_at = models.DateTimeField(null=True, blank=True)
    activated_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["deal", "professional"],
                condition=models.Q(status__in=["PENDING_APPROVAL", "ACTIVE"]),
                name="uniq_live_assignment_per_professional",
            ),
        ]
