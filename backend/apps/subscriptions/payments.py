"""Payment provider boundary.

No provider is implemented or simulated in this MVP. Until PAYMENT_PROVIDER and its credentials are
configured, every call here raises PaymentProviderNotConfigured, and the API answers 503.
A real integration must implement PaymentProvider and verify webhook signatures before it marks
anything as paid.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from django.conf import settings

from apps.common.exceptions import DomainError


class PaymentProviderNotConfigured(DomainError):
    status_code = 503
    code = "payments_not_configured"

    def __init__(self):
        super().__init__("Онлайн-оплата пока не подключена. Свяжитесь с администрацией DOMIO.")


@dataclass(frozen=True)
class CheckoutSession:
    provider_reference: str
    redirect_url: str


class PaymentProvider(ABC):
    @abstractmethod
    def create_checkout(self, *, amount, currency, description, metadata) -> CheckoutSession: ...

    @abstractmethod
    def verify_webhook(self, *, body: bytes, headers) -> dict:
        """Return the verified event, or raise DomainError if the signature is invalid."""


def get_payment_provider() -> PaymentProvider:
    if not settings.PAYMENT_PROVIDER:
        raise PaymentProviderNotConfigured()
    # Registry for future providers. Add an entry here when a provider is implemented.
    registry: dict[str, type[PaymentProvider]] = {}
    provider_cls = registry.get(settings.PAYMENT_PROVIDER)
    if provider_cls is None:
        raise PaymentProviderNotConfigured()
    return provider_cls()
