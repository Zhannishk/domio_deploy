from django.conf import settings
from django.db import models

from apps.common.models import UUIDTimestampedModel


class DocumentCategory(models.TextChoices):
    SELLER_DOCUMENT = "SELLER_DOCUMENT", "Документ продавца"
    BUYER_DOCUMENT = "BUYER_DOCUMENT", "Документ покупателя"
    PROPERTY_DOCUMENT = "PROPERTY_DOCUMENT", "Документ на объект"
    AGREEMENT = "AGREEMENT", "Соглашение"
    PROFESSIONAL_DOCUMENT = "PROFESSIONAL_DOCUMENT", "Заключение специалиста"
    FINAL_DOCUMENT = "FINAL_DOCUMENT", "Итоговый документ"
    PAYMENT_RECEIPT = "PAYMENT_RECEIPT", "Квитанция об оплате"


class ReviewStatus(models.TextChoices):
    PENDING = "PENDING", "На проверке"
    APPROVED = "APPROVED", "Одобрено"
    REJECTED = "REJECTED", "Отклонено"
    NEEDS_CHANGES = "NEEDS_CHANGES", "Требуются изменения"


class Document(UUIDTimestampedModel):
    """Logical document. Each upload is a DocumentVersion; old versions are never overwritten."""

    deal = models.ForeignKey(
        "deals.Deal", null=True, blank=True, on_delete=models.PROTECT, related_name="documents"
    )
    property = models.ForeignKey(
        "properties.Property", null=True, blank=True, on_delete=models.PROTECT, related_name="documents"
    )
    category = models.CharField(max_length=30, choices=DocumentCategory.choices)
    title = models.CharField(max_length=200)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="documents")
    review_status = models.CharField(max_length=20, choices=ReviewStatus.choices, default=ReviewStatus.PENDING)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_comment = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                check=models.Q(deal__isnull=False) | models.Q(property__isnull=False),
                name="document_has_scope",
            ),
        ]
        indexes = [models.Index(fields=["deal", "category"])]


class DocumentVersion(UUIDTimestampedModel):
    document = models.ForeignKey(Document, on_delete=models.PROTECT, related_name="versions")
    version_number = models.PositiveIntegerField()
    storage_key = models.CharField(max_length=512, unique=True)
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    size_bytes = models.PositiveBigIntegerField()
    sha256 = models.CharField(max_length=64)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering = ["-version_number"]
        constraints = [
            models.UniqueConstraint(fields=["document", "version_number"], name="uniq_document_version"),
        ]


class DocumentApprovalDecision(models.TextChoices):
    APPROVED = "APPROVED", "Одобрено"
    NEEDS_CHANGES = "NEEDS_CHANGES", "Требуются изменения"


class DocumentApproval(UUIDTimestampedModel):
    """One participant's decision on one version of a deal document.

    Each version starts with no decisions, so a new upload needs fresh approval from everyone.
    """

    version = models.ForeignKey(DocumentVersion, on_delete=models.CASCADE, related_name="approvals")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="document_approvals")
    decision = models.CharField(max_length=20, choices=DocumentApprovalDecision.choices)
    comment = models.CharField(max_length=500, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["version", "user"], name="unique_approval_per_version_user"),
        ]
