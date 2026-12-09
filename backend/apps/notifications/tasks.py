from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from apps.notifications.models import EmailDelivery, Notification


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=60, max_retries=5)
def send_notification_email(self, notification_id: str) -> None:
    notification = Notification.objects.select_related("recipient").get(pk=notification_id)
    delivery = EmailDelivery.objects.filter(notification=notification).order_by("created_at").last()
    if delivery is None or delivery.status == EmailDelivery.Status.SENT:
        return

    delivery.attempts += 1
    try:
        send_mail(
            subject=notification.title,
            message=f"{notification.body}\n\n{settings.FRONTEND_BASE_URL}",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[notification.recipient.email],
            fail_silently=False,
        )
    except Exception as exc:  # noqa: BLE001 - recorded, then retried by Celery
        delivery.status = EmailDelivery.Status.FAILED
        delivery.last_error = str(exc)[:500]
        delivery.save(update_fields=["attempts", "status", "last_error", "updated_at"])
        raise

    delivery.status = EmailDelivery.Status.SENT
    delivery.sent_at = timezone.now()
    delivery.last_error = ""
    delivery.save(update_fields=["attempts", "status", "sent_at", "last_error", "updated_at"])
