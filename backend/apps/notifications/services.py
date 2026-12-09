from django.db import transaction

from apps.notifications.channels import CHANNELS
from apps.notifications.models import EmailDelivery, Notification, NotificationKind


def notify(*, user, kind: str, title: str, body: str = "", data: dict | None = None) -> Notification | None:
    """Create a notification and dispatch to channels after the surrounding transaction commits.

    Called from inside service transactions. Nothing is sent if the transaction rolls back.
    """
    if user is None:
        return None
    kind = kind if kind in NotificationKind.values else NotificationKind.OTHER.value

    def _dispatch():
        notification = Notification.objects.create(recipient=user, kind=kind, title=title, body=body, data=data or {})
        EmailDelivery.objects.create(notification=notification, to_email=user.email)
        for channel in CHANNELS:
            channel.deliver(notification)

    transaction.on_commit(_dispatch)
    return None


def unread_count(user) -> int:
    return Notification.objects.filter(recipient=user, read_at__isnull=True).count()
