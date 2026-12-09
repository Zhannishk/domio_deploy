from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from apps.audit import services as audit
from apps.deals.models import DealRequest, DealRequestStatus, DealTask, TaskStatus
from apps.deals import services as deal_services
from apps.notifications.services import notify


@shared_task
def expire_stale_deal_requests() -> int:
    """Mark pending requests past their expiry as EXPIRED. Runs hourly via Celery beat."""
    now = timezone.now()
    stale = DealRequest.objects.filter(status=DealRequestStatus.PENDING_SELLER, expires_at__lte=now)
    ids = list(stale.values_list("pk", flat=True))
    if ids:
        DealRequest.objects.filter(pk__in=ids).update(status=DealRequestStatus.EXPIRED, responded_at=now)
        audit.record(action="deal_request.expired_batch", entity_type="deal_request", entity_id="",
                     metadata={"count": len(ids)})
    return len(ids)


@shared_task
def send_task_deadline_reminders() -> int:
    """Notify assignees of tasks due within 2 days. Each task is reminded once."""
    now = timezone.now()
    horizon = (now + timedelta(days=2)).date()
    due = DealTask.objects.filter(
        status=TaskStatus.PENDING,
        due_date__lte=horizon,
        due_date__gte=now.date(),
        reminder_sent_at__isnull=True,
        assigned_to__isnull=False,
    ).select_related("assigned_to", "deal")

    count = 0
    for task in due:
        notify(
            user=task.assigned_to,
            kind="task.deadline",
            title="Приближается срок задачи",
            body=f"Задача «{task.title}» должна быть выполнена до {task.due_date:%d.%m.%Y}.",
            data={"deal_id": str(task.deal_id), "task_id": str(task.pk)},
        )
        task.reminder_sent_at = now
        task.save(update_fields=["reminder_sent_at", "updated_at"])
        count += 1
    return count


@shared_task
def expire_overdue_deposits() -> int:
    """Cancel deals whose deposit was not paid within one day. Runs every 15 minutes via Celery beat."""
    return deal_services.expire_overdue_deposits()
