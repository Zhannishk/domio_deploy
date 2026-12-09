from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.common.models import UUIDTimestampedModel


class NotificationKind(models.TextChoices):
    DEAL_REQUEST_NEW = "deal_request.new", "Новое предложение"
    OFFER_ACCEPTED = "offer.accepted", "Предложение принято"
    OFFER_REJECTED = "offer.rejected", "Предложение отклонено"
    TERMS_NEW_VERSION = "terms.new_version", "Новая версия условий"
    APPROVAL_REQUIRED = "approval.required", "Требуется согласование"
    PROFESSIONAL_INVITATION = "professional.invitation", "Приглашение специалиста"
    PROFESSIONAL_RESPONSE = "professional.response", "Ответ специалиста"
    PROFESSIONAL_APPROVED = "professional.approved", "Специалист одобрен сторонами"
    DOCUMENT_UPLOADED = "document.uploaded", "Новый документ"
    DOCUMENT_REVIEWED = "document.reviewed", "Документ проверен"
    PROFESSIONAL_CONCLUSION = "professional.conclusion", "Новое заключение"
    TASK_DEADLINE = "task.deadline", "Приближается срок задачи"
    DEAL_STATUS_CHANGED = "deal.status_changed", "Статус сделки изменён"
    OTHER = "other", "Прочее"


class Notification(UUIDTimestampedModel):
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=60, choices=NotificationKind.choices, default=NotificationKind.OTHER)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    data = models.JSONField(default=dict, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["recipient", "read_at"])]

    def mark_read(self):
        if self.read_at is None:
            self.read_at = timezone.now()
            self.save(update_fields=["read_at", "updated_at"])


class EmailDelivery(UUIDTimestampedModel):
    """Outbox row so email sending is retried and observable. Delivery itself runs in Celery."""

    class Status(models.TextChoices):
        QUEUED = "QUEUED", "В очереди"
        SENT = "SENT", "Отправлено"
        FAILED = "FAILED", "Ошибка"

    notification = models.ForeignKey(Notification, on_delete=models.CASCADE, related_name="email_deliveries")
    to_email = models.EmailField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.CharField(max_length=500, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
