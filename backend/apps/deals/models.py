from django.conf import settings
from django.db import models

from apps.common.models import UUIDTimestampedModel

User = settings.AUTH_USER_MODEL


class DealRequestStatus(models.TextChoices):
    PENDING_SELLER = "PENDING_SELLER", "Ожидает ответа продавца"
    ACCEPTED = "ACCEPTED", "Принят"
    REJECTED = "REJECTED", "Отклонён"
    WITHDRAWN = "WITHDRAWN", "Отозван"
    EXPIRED = "EXPIRED", "Истёк"
    UNAVAILABLE = "UNAVAILABLE", "Недоступен"


class DealRequest(UUIDTimestampedModel):
    """A buyer's offer on an active listing. Many may exist per listing; accepting one starts a Deal."""

    listing = models.ForeignKey("listings.Listing", on_delete=models.PROTECT, related_name="deal_requests")
    buyer = models.ForeignKey(User, on_delete=models.PROTECT, related_name="deal_requests")
    proposed_price = models.DecimalField(max_digits=14, decimal_places=2)
    message = models.CharField(max_length=1000, blank=True)
    status = models.CharField(max_length=20, choices=DealRequestStatus.choices, default=DealRequestStatus.PENDING_SELLER)
    expires_at = models.DateTimeField()
    responded_at = models.DateTimeField(null=True, blank=True)
    deal = models.ForeignKey("deals.Deal", null=True, blank=True, on_delete=models.SET_NULL, related_name="source_requests")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["listing", "buyer"],
                condition=models.Q(status="PENDING_SELLER"),
                name="uniq_pending_request_per_buyer_listing",
            ),
            models.CheckConstraint(check=models.Q(proposed_price__gt=0), name="deal_request_price_positive"),
        ]
        indexes = [models.Index(fields=["listing", "status"])]


class DealStatus(models.TextChoices):
    TERMS_AGREEMENT = "TERMS_AGREEMENT", "Согласование условий"
    DOCUMENT_PREPARATION = "DOCUMENT_PREPARATION", "Подготовка документов"
    PROFESSIONAL_REVIEW = "PROFESSIONAL_REVIEW", "Проверка специалистами"
    PAYMENT_PROCESS = "PAYMENT_PROCESS", "Расчёты"
    REGISTRATION = "REGISTRATION", "Регистрация"
    COMPLETED = "COMPLETED", "Завершена"
    CANCELLED = "CANCELLED", "Отменена"
    DISPUTED = "DISPUTED", "Спор"


TERMINAL_DEAL_STATUSES = (DealStatus.COMPLETED, DealStatus.CANCELLED)


class Deal(UUIDTimestampedModel):
    listing = models.ForeignKey("listings.Listing", on_delete=models.PROTECT, related_name="deals")
    buyer = models.ForeignKey(User, on_delete=models.PROTECT, related_name="buyer_deals")
    seller = models.ForeignKey(User, on_delete=models.PROTECT, related_name="seller_deals")
    status = models.CharField(max_length=30, choices=DealStatus.choices, default=DealStatus.TERMS_AGREEMENT)
    status_before_dispute = models.CharField(max_length=30, choices=DealStatus.choices, blank=True)
    current_terms = models.ForeignKey(
        "deals.DealTermsVersion", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    cancel_reason = models.CharField(max_length=500, blank=True)
    dispute_reason = models.CharField(max_length=500, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    deposit_due_at = models.DateTimeField(null=True, blank=True)
    deposit_confirmed_at = models.DateTimeField(null=True, blank=True)
    cancel_fault = models.CharField(max_length=10, blank=True)  # BUYER | SELLER | NONE, set by admin on dispute cancel

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # Database-level guard: at most one non-terminal deal per listing.
            models.UniqueConstraint(
                fields=["listing"],
                condition=~models.Q(status__in=["COMPLETED", "CANCELLED"]),
                name="one_active_deal_per_listing",
            ),
            models.CheckConstraint(
                check=~models.Q(buyer=models.F("seller")),
                name="deal_buyer_differs_from_seller",
            ),
        ]

    @property
    def is_terminal(self) -> bool:
        return self.status in TERMINAL_DEAL_STATUSES


class ParticipantRole(models.TextChoices):
    BUYER = "BUYER", "Покупатель"
    SELLER = "SELLER", "Продавец"
    PROFESSIONAL = "PROFESSIONAL", "Специалист"


class DealParticipant(UUIDTimestampedModel):
    deal = models.ForeignKey(Deal, on_delete=models.PROTECT, related_name="participants")
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="deal_participations")
    role = models.CharField(max_length=20, choices=ParticipantRole.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["deal", "user", "role"], name="uniq_deal_participant_role"),
        ]


class TermsStatus(models.TextChoices):
    PENDING = "PENDING", "На согласовании"
    ACCEPTED = "ACCEPTED", "Согласовано"
    REJECTED = "REJECTED", "Отклонено"
    SUPERSEDED = "SUPERSEDED", "Заменено новой версией"


class PaymentMethod(models.TextChoices):
    CASH = "CASH", "Наличные"
    MORTGAGE = "MORTGAGE", "Ипотека"
    COMBINED = "COMBINED", "Комбинированная"


class DealTermsVersion(UUIDTimestampedModel):
    """Immutable version of deal terms. Never overwritten; a change creates the next version number."""

    deal = models.ForeignKey(Deal, on_delete=models.PROTECT, related_name="terms_versions")
    version_number = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=TermsStatus.choices, default=TermsStatus.PENDING)
    price = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, default="KZT")
    payment_method = models.CharField(max_length=20, choices=PaymentMethod.choices)
    payment_conditions = models.TextField(blank=True)
    deposit_conditions = models.TextField(blank=True)
    mortgage_details = models.TextField(blank=True)
    handover_date = models.DateField(null=True, blank=True)
    vacating_date = models.DateField(null=True, blank=True)
    included_items = models.TextField(blank=True, help_text="Мебель и техника, передаваемые с квартирой.")
    additional_conditions = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering = ["-version_number"]
        constraints = [
            models.UniqueConstraint(fields=["deal", "version_number"], name="uniq_terms_version_per_deal"),
            models.CheckConstraint(check=models.Q(price__gt=0), name="terms_price_positive"),
        ]


class DealTermsApproval(UUIDTimestampedModel):
    """Approval is tied to one terms version. A new version starts with no approvals."""

    terms = models.ForeignKey(DealTermsVersion, on_delete=models.PROTECT, related_name="approvals")
    participant_role = models.CharField(max_length=20, choices=ParticipantRole.choices)
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    approved = models.BooleanField()
    comment = models.CharField(max_length=500, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["terms", "user"], name="uniq_terms_approval_per_user"),
        ]


class TaskStatus(models.TextChoices):
    PENDING = "PENDING", "В работе"
    DONE = "DONE", "Выполнено"


class DealTask(UUIDTimestampedModel):
    deal = models.ForeignKey(Deal, on_delete=models.PROTECT, related_name="tasks")
    stage = models.CharField(max_length=40)
    title = models.CharField(max_length=200)
    mandatory = models.BooleanField(default=True)
    status = models.CharField(max_length=20, choices=TaskStatus.choices, default=TaskStatus.PENDING)
    assigned_to = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    due_date = models.DateField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    reminder_sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["stage", "created_at"]


class DealCompletionConfirmation(UUIDTimestampedModel):
    deal = models.ForeignKey(Deal, on_delete=models.PROTECT, related_name="completion_confirmations")
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    role = models.CharField(max_length=20, choices=ParticipantRole.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["deal", "role"], name="uniq_completion_confirmation_per_role"),
        ]


class DealActivity(UUIDTimestampedModel):
    deal = models.ForeignKey(Deal, on_delete=models.PROTECT, related_name="activities")
    actor = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    action = models.CharField(max_length=60)
    payload = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]


class DealComment(UUIDTimestampedModel):
    """Comment attached to a deal, and optionally to a specific task, terms version, or document."""

    deal = models.ForeignKey(Deal, on_delete=models.PROTECT, related_name="comments")
    author = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    body = models.TextField(max_length=2000)
    task = models.ForeignKey(DealTask, null=True, blank=True, on_delete=models.PROTECT, related_name="comments")
    terms = models.ForeignKey(DealTermsVersion, null=True, blank=True, on_delete=models.PROTECT, related_name="comments")
    document = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.PROTECT, related_name="comments")

    class Meta:
        ordering = ["created_at"]


class PaymentKind(models.TextChoices):
    DEPOSIT = "DEPOSIT", "Задаток"
    FULL_PAYMENT = "FULL_PAYMENT", "Полная оплата"
    DEPOSIT_RETURN = "DEPOSIT_RETURN", "Возврат задатка"
    PLATFORM_FEE = "PLATFORM_FEE", "Комиссия платформы"


class PaymentStatus(models.TextChoices):
    OBLIGATION = "OBLIGATION", "Ожидает оплаты"
    CLAIMED = "CLAIMED", "Оплата отмечена, ждёт подтверждения"
    CONFIRMED = "CONFIRMED", "Подтверждено"
    CANCELLED = "CANCELLED", "Отменено"


class DealPayment(UUIDTimestampedModel):
    """A payment obligation inside a deal. Money moves between the parties directly, or to the platform for fees.

    The payer marks a payment with a receipt; the payee confirms it. Platform fees are confirmed by an admin.
    """

    deal = models.ForeignKey(Deal, on_delete=models.PROTECT, related_name="payments")
    kind = models.CharField(max_length=20, choices=PaymentKind.choices)
    status = models.CharField(max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.OBLIGATION)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    payer = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    payee = models.ForeignKey(User, null=True, blank=True, on_delete=models.PROTECT, related_name="+")  # None = platform
    receipt_document = models.ForeignKey(
        "documents.Document", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    claimed_at = models.DateTimeField(null=True, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    confirmed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.CheckConstraint(check=models.Q(amount__gt=0), name="deal_payment_amount_positive"),
        ]
        indexes = [models.Index(fields=["deal", "kind", "status"])]


class DisputeProposal(UUIDTimestampedModel):
    """A party's proposed outcome for a disputed deal. The admin reads both and makes the final decision."""

    deal = models.ForeignKey(Deal, on_delete=models.CASCADE, related_name="dispute_proposals")
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    role = models.CharField(max_length=10, choices=[("BUYER", "Покупатель"), ("SELLER", "Продавец")])
    fault = models.CharField(max_length=10, choices=[("BUYER", "Покупатель"), ("SELLER", "Продавец"), ("NONE", "Никто")])
    comment = models.CharField(max_length=500, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["deal", "user"], name="uniq_dispute_proposal_per_user"),
        ]
