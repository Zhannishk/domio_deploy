"""Delivery channels. In-app is synchronous. Email is queued. SMS and push are registered
as stubs with the same interface so they can be added without changing callers."""

from abc import ABC, abstractmethod


class Channel(ABC):
    name: str

    @abstractmethod
    def deliver(self, notification) -> None: ...


class InAppChannel(Channel):
    name = "in_app"

    def deliver(self, notification) -> None:
        # The row itself is the in-app delivery.
        return None


class EmailChannel(Channel):
    name = "email"

    def deliver(self, notification) -> None:
        from apps.notifications.tasks import send_notification_email

        send_notification_email.delay(str(notification.pk))


CHANNELS: list[Channel] = [InAppChannel(), EmailChannel()]
