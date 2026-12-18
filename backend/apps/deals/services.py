"""Business operations for deal requests, deals, terms, tasks, disputes, and completion.

Rules implemented here are summarised in docs/BUSINESS_RULES.md. Views call these functions;
nothing else changes deal or listing status.
"""

from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone

from apps.audit import services as audit
from apps.common.exceptions import ConflictError, DomainError, InvalidTransitionError, PermissionDeniedError
from apps.deals import checklist
from apps.deals.models import DealPayment, DisputeProposal, PaymentKind, PaymentStatus
from apps.deals.access import DealAccess, deal_access_for
from apps.deals.models import (
    TERMINAL_DEAL_STATUSES,
    Deal,
    DealActivity,
    DealCompletionConfirmation,
    DealComment,
    DealRequest,
    DealRequestStatus,
    DealStatus,
    DealTask,
    DealTermsApproval,
    DealTermsVersion,
    DealParticipant,
    ParticipantRole,
    PaymentMethod,
    TaskStatus,
    TermsStatus,
)
from apps.notifications.services import notify as notify_user
from apps.listings.models import Listing, ListingStatus
from apps.properties.models import OwnershipStatus, PropertyOwnership, PropertyRepresentation, RepresentationStatus

# ---------------------------------------------------------------- deal requests


@transaction.atomic
def create_deal_request(*, listing_id, buyer, proposed_price, message: str = "", ip=None) -> DealRequest:
    listing = Listing.objects.select_for_update().select_related("publisher").filter(pk=listing_id).first()
    if listing is None:
        from apps.common.exceptions import NotFoundError

        raise NotFoundError("Объявление не найдено.", code="listing_not_found")
    if listing.status != ListingStatus.ACTIVE:
        raise DomainError("Предложение можно отправить только по активному объявлению.", code="listing_not_active")
    if listing.publisher_id == buyer.pk:
        raise DomainError("Нельзя отправить предложение на собственное объявление.", code="own_listing")
    if proposed_price is None or proposed_price <= 0:
        raise DomainError("Цена должна быть больше нуля.", code="invalid_price")

    expires_at = timezone.now() + timedelta(days=settings.DEAL_REQUEST_TTL_DAYS)
    try:
        with transaction.atomic():  # savepoint, so the outer transaction survives the IntegrityError
            request = DealRequest.objects.create(
                listing=listing,
                buyer=buyer,
                proposed_price=proposed_price,
                message=message[:1000],
                expires_at=expires_at,
            )
    except IntegrityError as exc:
        raise ConflictError("У вас уже есть активное предложение по этому объявлению.", code="duplicate_request") from exc

    audit.record(action="deal_request.created", entity_type="listing", entity_id=listing.pk, actor=buyer,
                 metadata={"request_id": str(request.pk)}, ip=ip)
    notify_user(
        user=listing.publisher,
        kind="deal_request.new",
        title="Новое предложение по объявлению",
        body=f"Поступило предложение: {proposed_price} {listing.currency}.",
        data={"listing_id": str(listing.pk), "request_id": str(request.pk)},
    )
    return request


@transaction.atomic
def withdraw_deal_request(*, request: DealRequest, buyer, ip=None) -> DealRequest:
    request = DealRequest.objects.select_for_update().get(pk=request.pk)
    if request.buyer_id != buyer.pk:
        raise PermissionDeniedError("Отозвать можно только собственное предложение.")
    if request.status != DealRequestStatus.PENDING_SELLER:
        raise InvalidTransitionError("Предложение уже обработано.")
    request.status = DealRequestStatus.WITHDRAWN
    request.responded_at = timezone.now()
    request.save(update_fields=["status", "responded_at", "updated_at"])
    audit.record(action="deal_request.withdrawn", entity_type="deal_request", entity_id=request.pk, actor=buyer, ip=ip)
    return request


@transaction.atomic
def reject_deal_request(*, request: DealRequest, seller, ip=None) -> DealRequest:
    request = DealRequest.objects.select_for_update().select_related("listing", "buyer").get(pk=request.pk)
    _assert_seller_of_listing(listing=request.listing, user=seller)
    if request.status != DealRequestStatus.PENDING_SELLER:
        raise InvalidTransitionError("Предложение уже обработано.")
    request.status = DealRequestStatus.REJECTED
    request.responded_at = timezone.now()
    request.save(update_fields=["status", "responded_at", "updated_at"])
    audit.record(action="deal_request.rejected", entity_type="deal_request", entity_id=request.pk, actor=seller, ip=ip)
    notify_user(
        user=request.buyer,
        kind="offer.rejected",
        title="Предложение отклонено",
        body="Продавец отклонил ваше предложение.",
        data={"request_id": str(request.pk)},
    )
    return request


def _has_selling_authority(*, user, prop) -> bool:
    """Accepting an offer requires verified ownership or verified representation of the property.
    Publishing a listing alone grants no such authority."""
    owns = PropertyOwnership.objects.filter(property=prop, owner=user, status=OwnershipStatus.VERIFIED).exists()
    represents = PropertyRepresentation.objects.filter(
        property=prop, representative=user, status=RepresentationStatus.VERIFIED
    ).exists()
    return owns or represents


def _assert_seller_of_listing(*, listing: Listing, user):
    if listing.publisher_id != user.pk:
        raise PermissionDeniedError("Отвечать на предложения может только автор объявления.")


@transaction.atomic
def accept_deal_request(*, request_id, seller, ip=None) -> Deal:
    """Start a Deal from an accepted request. Serialised per listing with SELECT ... FOR UPDATE.

    Steps follow docs/BUSINESS_RULES.md section 3.
    """
    request = DealRequest.objects.select_related("listing__property", "listing__publisher").get(pk=request_id)

    # 1-2. Lock the listing. Every concurrent accept for the same listing waits here.
    listing = Listing.objects.select_for_update().get(pk=request.listing_id)

    # 3. Listing must still be ACTIVE.
    if listing.status != ListingStatus.ACTIVE:
        raise ConflictError("Объявление уже не активно.", code="listing_unavailable")

    # 4. Request must still be pending and not expired.
    request = DealRequest.objects.select_for_update().get(pk=request.pk)
    if request.status != DealRequestStatus.PENDING_SELLER:
        raise InvalidTransitionError("Предложение уже обработано.")
    if request.expires_at <= timezone.now():
        # The expire task marks stale requests EXPIRED; no state is written on this rejected path.
        raise InvalidTransitionError("Срок действия предложения истёк.", code="request_expired")

    # 5. Seller authority.
    _assert_seller_of_listing(listing=listing, user=seller)
    if not _has_selling_authority(user=seller, prop=listing.property):
        raise PermissionDeniedError(
            "Для принятия предложения нужно подтверждённое право собственности или полномочия представителя."
        )

    try:
        # 6. Create Deal. The partial unique index is the last line of defence.
        with transaction.atomic():
            deal = Deal.objects.create(listing=listing, buyer=request.buyer, seller=seller)
    except IntegrityError as exc:
        raise ConflictError("По этому объявлению уже ведётся сделка.", code="listing_under_deal") from exc

    # 7. No terms version is created on acceptance. The parties fill in their own terms with propose_terms;
    #    the offered price stays on the accepted request.

    # 8. Participants.
    DealParticipant.objects.create(deal=deal, user=request.buyer, role=ParticipantRole.BUYER)
    DealParticipant.objects.create(deal=deal, user=seller, role=ParticipantRole.SELLER)

    # Default checklist for the chosen payment method.
    for stage, title, mandatory in checklist.checklist_for(PaymentMethod.CASH):
        DealTask.objects.create(deal=deal, stage=stage, title=title, mandatory=mandatory)
    # Note: the checklist is recalculated when payment method changes in a new terms version
    # (see propose_terms). Tasks are never deleted; new financing tasks are appended.

    # 9. Listing becomes UNDER_DEAL.
    listing.status = ListingStatus.UNDER_DEAL
    listing.save(update_fields=["status", "updated_at"])

    # 10. Other pending requests become UNAVAILABLE. The accepted request is linked to the deal.
    DealRequest.objects.filter(listing=listing, status=DealRequestStatus.PENDING_SELLER).exclude(pk=request.pk).update(
        status=DealRequestStatus.UNAVAILABLE, responded_at=timezone.now()
    )
    request.status = DealRequestStatus.ACCEPTED
    request.responded_at = timezone.now()
    request.deal = deal
    request.save(update_fields=["status", "responded_at", "deal", "updated_at"])

    # 11. Commit happens when the atomic block exits.
    record_activity(deal=deal, actor=seller, action="deal.created", payload={"request_id": str(request.pk)})
    audit.record(action="deal.created", entity_type="deal", entity_id=deal.pk, actor=seller,
                 metadata={"listing_id": str(listing.pk), "offered_price": str(request.proposed_price)}, ip=ip)
    notify_user(
        user=request.buyer,
        kind="offer.accepted",
        title="Предложение принято",
        body="Продавец принял ваше предложение. Сделка создана, согласуйте условия.",
        data={"deal_id": str(deal.pk)},
    )
    return deal


# ---------------------------------------------------------------- activity and comments


def record_activity(*, deal: Deal, actor, action: str, payload: dict | None = None) -> DealActivity:
    return DealActivity.objects.create(deal=deal, actor=actor if actor and actor.is_authenticated else None,
                                       action=action, payload=payload or {})


@transaction.atomic
def add_comment(*, deal: Deal, author, body: str, task=None, terms=None, document=None) -> DealComment:
    if deal_access_for(user=author, deal=deal) is None:
        raise PermissionDeniedError("Комментировать может только участник сделки.")
    if not body.strip():
        raise DomainError("Комментарий не может быть пустым.", code="empty_comment")
    comment = DealComment.objects.create(deal=deal, author=author, body=body.strip(), task=task, terms=terms, document=document)
    record_activity(deal=deal, actor=author, action="comment.added", payload={"comment_id": str(comment.pk)})
    return comment


# ---------------------------------------------------------------- terms


def _assert_participant(*, deal: Deal, user, roles=(DealAccess.BUYER, DealAccess.SELLER)):
    access = deal_access_for(user=user, deal=deal)
    if access not in roles:
        raise PermissionDeniedError("Это действие доступно только сторонам сделки.")
    return access


def _assert_open_for_terms(deal: Deal):
    if deal.status not in (DealStatus.TERMS_AGREEMENT, DealStatus.DOCUMENT_PREPARATION):
        raise InvalidTransitionError("Условия можно менять только до проверки специалистами.")


@transaction.atomic
def propose_terms(*, deal: Deal, user, fields: dict, ip=None) -> DealTermsVersion:
    deal = Deal.objects.select_for_update().get(pk=deal.pk)
    _assert_participant(deal=deal, user=user)
    _assert_open_for_terms(deal)

    # Previous pending versions are superseded. Accepted ones stay accepted until replaced.
    deal.terms_versions.filter(status=TermsStatus.PENDING).update(status=TermsStatus.SUPERSEDED)
    next_number = (deal.terms_versions.aggregate(m=Max("version_number"))["m"] or 0) + 1
    version = DealTermsVersion.objects.create(deal=deal, version_number=next_number, created_by=user, **fields)

    _append_missing_financing_tasks(deal=deal, payment_method=version.payment_method)
    record_activity(deal=deal, actor=user, action="terms.version_proposed", payload={"version": next_number})
    audit.record(action="terms.proposed", entity_type="deal", entity_id=deal.pk, actor=user,
                 metadata={"version": next_number}, ip=ip)
    other = deal.seller if user.pk == deal.buyer_id else deal.buyer
    notify_user(user=other, kind="terms.new_version", title="Новая версия условий",
                     body=f"Версия {next_number} требует вашего согласования.",
                     data={"deal_id": str(deal.pk), "terms_id": str(version.pk)})
    return version


def _append_missing_financing_tasks(*, deal: Deal, payment_method: str):
    """Add financing tasks required by a new payment method. Existing tasks are never removed."""
    for stage, title, mandatory in checklist.FINANCING_TASKS.get(payment_method, []):
        if not deal.tasks.filter(title=title).exists():
            DealTask.objects.create(deal=deal, stage=stage, title=title, mandatory=mandatory)


@transaction.atomic
def approve_terms(*, terms: DealTermsVersion, user, approved: bool, comment: str = "", ip=None) -> DealTermsVersion:
    terms = DealTermsVersion.objects.select_for_update().select_related("deal").get(pk=terms.pk)
    deal = terms.deal
    access = _assert_participant(deal=deal, user=user)
    _assert_open_for_terms(deal)

    if terms.status != TermsStatus.PENDING:
        raise InvalidTransitionError("Эта версия условий уже не находится на согласовании.")

    DealTermsApproval.objects.update_or_create(
        terms=terms,
        user=user,
        defaults={"participant_role": ParticipantRole.BUYER if access == DealAccess.BUYER else ParticipantRole.SELLER,
                  "approved": approved, "comment": comment[:500]},
    )

    if not approved:
        terms.status = TermsStatus.REJECTED
        terms.save(update_fields=["status", "updated_at"])
        record_activity(deal=deal, actor=user, action="terms.rejected", payload={"version": terms.version_number})
        return terms

    # Both required parties must approve THIS version.
    approving_roles = set(
        DealTermsApproval.objects.filter(terms=terms, approved=True).values_list("participant_role", flat=True)
    )
    if {ParticipantRole.BUYER, ParticipantRole.SELLER} <= approving_roles:
        deal.terms_versions.filter(status=TermsStatus.ACCEPTED).update(status=TermsStatus.SUPERSEDED)
        terms.status = TermsStatus.ACCEPTED
        terms.save(update_fields=["status", "updated_at"])
        deal.current_terms = terms
        deal.save(update_fields=["current_terms", "updated_at"])
        record_activity(deal=deal, actor=user, action="terms.accepted", payload={"version": terms.version_number})
        audit.record(action="terms.accepted", entity_type="deal", entity_id=deal.pk, actor=user,
                     metadata={"version": terms.version_number}, ip=ip)
        _ensure_deposit(deal=deal, terms=terms)
    else:
        record_activity(deal=deal, actor=user, action="terms.approved", payload={"version": terms.version_number})
        other = deal.seller if user.pk == deal.buyer_id else deal.buyer
        notify_user(user=other, kind="approval.required", title="Требуется согласование",
                         body=f"Подтвердите версию условий {terms.version_number}.",
                         data={"deal_id": str(deal.pk), "terms_id": str(terms.pk)})
    return terms


# ---------------------------------------------------------------- status transitions

# Allowed moves for operations that change stage. COMPLETED is excluded on purpose: see complete_deal().
_ALLOWED_TRANSITIONS = {
    DealStatus.TERMS_AGREEMENT: {DealStatus.DOCUMENT_PREPARATION, DealStatus.CANCELLED, DealStatus.DISPUTED},
    DealStatus.DOCUMENT_PREPARATION: {DealStatus.PROFESSIONAL_REVIEW, DealStatus.CANCELLED, DealStatus.DISPUTED},
    DealStatus.PROFESSIONAL_REVIEW: {DealStatus.DOCUMENT_PREPARATION, DealStatus.PAYMENT_PROCESS,
                                     DealStatus.CANCELLED, DealStatus.DISPUTED},
    DealStatus.PAYMENT_PROCESS: {DealStatus.REGISTRATION, DealStatus.CANCELLED, DealStatus.DISPUTED},
    DealStatus.REGISTRATION: {DealStatus.CANCELLED, DealStatus.DISPUTED},
    DealStatus.DISPUTED: set(),  # only admin resume / cancel, handled below
}


def can_transition(current: str, target: str) -> bool:
    return target in _ALLOWED_TRANSITIONS.get(current, set())


@transaction.atomic
def transition_deal(*, deal: Deal, actor, target: str, reason: str = "", ip=None) -> Deal:
    deal = Deal.objects.select_for_update().select_related("listing").get(pk=deal.pk)
    if deal.is_terminal:
        raise InvalidTransitionError("Сделка уже завершена или отменена.")
    if target == DealStatus.COMPLETED:
        raise InvalidTransitionError("Завершение сделки выполняется отдельно и требует подтверждения сторон.",
                                     code="use_complete_endpoint")
    if deal.status == DealStatus.DISPUTED:
        raise InvalidTransitionError("Сделка приостановлена из-за спора. Изменить статус может только администратор.",
                                     code="deal_disputed")
    if not can_transition(deal.status, target):
        raise InvalidTransitionError(f"Переход из статуса {deal.status} в {target} недопустим.")

    access = deal_access_for(user=actor, deal=deal)
    if not (access or actor.is_admin_user):
        raise PermissionDeniedError("Нет доступа к сделке.")

    if target == DealStatus.DOCUMENT_PREPARATION and deal.status == DealStatus.TERMS_AGREEMENT:
        if deal.current_terms is None or deal.current_terms.status != TermsStatus.ACCEPTED:
            raise InvalidTransitionError("Сначала согласуйте условия обеими сторонами.", code="terms_not_accepted")

    if target == DealStatus.DOCUMENT_PREPARATION and deal.deposit_confirmed_at is None:
        raise InvalidTransitionError("Сначала покупатель вносит задаток, а продавец его подтверждает.",
                                     code="deposit_not_confirmed")
    if target == DealStatus.CANCELLED and deal.deposit_confirmed_at is not None:
        raise InvalidTransitionError("Задаток уже внесён: отмена возможна только через спор с решением администратора.",
                                     code="deposit_paid_use_dispute")
    if target == DealStatus.PAYMENT_PROCESS:
        _ensure_full_payment(deal)

    if target == DealStatus.CANCELLED:
        if not reason.strip():
            raise DomainError("Укажите причину отмены.", code="reason_required")
        deal.cancel_reason = reason[:500]
        deal.cancelled_at = timezone.now()
        deal.listing.status = ListingStatus.ACTIVE
        deal.listing.save(update_fields=["status", "updated_at"])

    if target == DealStatus.DISPUTED:
        if not reason.strip():
            raise DomainError("Опишите суть спора.", code="reason_required")
        deal.status_before_dispute = deal.status
        deal.dispute_reason = reason[:500]

    deal.status = target
    deal.save()
    record_activity(deal=deal, actor=actor, action="deal.status_changed", payload={"to": target})
    audit.record(action="deal.status_changed", entity_type="deal", entity_id=deal.pk, actor=actor,
                 metadata={"to": target}, ip=ip)
    _notify_parties(deal, actor, title="Статус сделки изменён", body=f"Новый статус: {target}.")
    return deal


@transaction.atomic
def resume_disputed_deal(*, deal: Deal, admin, ip=None) -> Deal:
    deal = Deal.objects.select_for_update().get(pk=deal.pk)
    if not admin.is_admin_user:
        raise PermissionDeniedError("Возобновить сделку может только администратор.")
    if deal.status != DealStatus.DISPUTED or not deal.status_before_dispute:
        raise InvalidTransitionError("Сделка не находится в споре.")
    deal.status = deal.status_before_dispute
    deal.status_before_dispute = ""
    deal.save(update_fields=["status", "status_before_dispute", "updated_at"])
    record_activity(deal=deal, actor=admin, action="deal.dispute_resolved", payload={"to": deal.status})
    audit.record(action="deal.dispute_resolved", entity_type="deal", entity_id=deal.pk, actor=admin, ip=ip)
    return deal


@transaction.atomic
def cancel_disputed_deal(*, deal: Deal, admin, reason: str, fault: str, ip=None) -> Deal:
    deal = Deal.objects.select_for_update().select_related("listing").get(pk=deal.pk)
    if not admin.is_admin_user:
        raise PermissionDeniedError("Отменить спорную сделку может только администратор.")
    if deal.status != DealStatus.DISPUTED:
        raise InvalidTransitionError("Сделка не находится в споре.")
    if not reason.strip():
        raise DomainError("Укажите причину отмены.", code="reason_required")
    if fault not in CANCEL_FAULTS:
        raise DomainError("Укажите, кто виноват: покупатель, продавец или никто.", code="fault_required")
    if deal.payments.filter(kind=PaymentKind.DEPOSIT, status=PaymentStatus.CLAIMED).exists():
        raise DomainError("Сначала подтвердите или отклоните получение задатка.", code="deposit_claim_pending")

    deal.status = DealStatus.CANCELLED
    deal.cancel_reason = reason[:500]
    deal.cancel_fault = fault
    deal.cancelled_at = timezone.now()
    deal.listing.status = ListingStatus.ACTIVE
    deal.listing.save(update_fields=["status", "updated_at"])
    deal.save()
    _settle_deposit_on_cancel(deal=deal, fault=fault)
    record_activity(deal=deal, actor=admin, action="deal.cancelled", payload={"reason": reason[:500], "fault": fault})
    audit.record(action="deal.cancelled", entity_type="deal", entity_id=deal.pk, actor=admin,
                 metadata={"fault": fault}, ip=ip)
    return deal


# ---------------------------------------------------------------- tasks


@transaction.atomic
def complete_task(*, task: DealTask, user, ip=None) -> DealTask:
    task = DealTask.objects.select_for_update().select_related("deal").get(pk=task.pk)
    deal = task.deal
    access = deal_access_for(user=user, deal=deal)
    if not (access or user.is_admin_user):
        raise PermissionDeniedError("Нет доступа к сделке.")
    if deal.is_terminal:
        raise InvalidTransitionError("Сделка уже закрыта.")
    if task.status == TaskStatus.DONE:
        raise DomainError("Задача уже выполнена.", code="task_already_done")
    task.status = TaskStatus.DONE
    task.completed_at = timezone.now()
    task.completed_by = user
    task.save(update_fields=["status", "completed_at", "completed_by", "updated_at"])
    record_activity(deal=deal, actor=user, action="task.completed", payload={"task_id": str(task.pk), "title": task.title})
    audit.record(action="task.completed", entity_type="deal", entity_id=deal.pk, actor=user,
                 metadata={"task_id": str(task.pk)}, ip=ip)
    return task


@transaction.atomic
def create_task(*, deal: Deal, actor, title: str, stage: str, mandatory: bool, assigned_to=None, due_date=None) -> DealTask:
    access = deal_access_for(user=actor, deal=deal)
    if not (access in (DealAccess.BUYER, DealAccess.SELLER) or actor.is_admin_user):
        raise PermissionDeniedError("Задачи создают стороны сделки.")
    if deal.is_terminal:
        raise InvalidTransitionError("Сделка уже закрыта.")
    task = DealTask.objects.create(deal=deal, title=title, stage=stage, mandatory=mandatory,
                                   assigned_to=assigned_to, due_date=due_date)
    record_activity(deal=deal, actor=actor, action="task.created", payload={"task_id": str(task.pk)})
    return task


# ---------------------------------------------------------------- completion


def stage_progress(deal: Deal) -> dict[str, bool]:
    """A stage is complete when every mandatory task in it is DONE.

    A stage that holds only optional tasks (PROFESSIONAL_REVIEW in a cash deal) has nothing mandatory open,
    so it is complete. Requiring a mandatory task to exist made every default-checklist deal uncompletable.
    """
    progress: dict[str, bool] = {}
    for stage in checklist.DEFAULT_STAGES:
        mandatory = deal.tasks.filter(stage=stage, mandatory=True)
        progress[stage] = not mandatory.exclude(status=TaskStatus.DONE).exists()
    return progress


def completion_blockers(deal: Deal) -> list[str]:
    blockers = []
    if deal.status != DealStatus.REGISTRATION:
        blockers.append("deal_not_in_registration")
    if deal.tasks.filter(mandatory=True).exclude(status=TaskStatus.DONE).exists():
        blockers.append("mandatory_tasks_open")
    incomplete = [s for s, done in stage_progress(deal).items() if not done]
    if incomplete:
        blockers.append("mandatory_stages_incomplete")
    full_payments = deal.payments.filter(kind=PaymentKind.FULL_PAYMENT).exclude(status=PaymentStatus.CANCELLED)
    if not full_payments.filter(status=PaymentStatus.CONFIRMED).exists():
        blockers.append("full_payment_not_confirmed")
    confirmed_roles = set(deal.completion_confirmations.values_list("role", flat=True))
    if ParticipantRole.BUYER not in confirmed_roles:
        blockers.append("buyer_confirmation_missing")
    if ParticipantRole.SELLER not in confirmed_roles:
        blockers.append("seller_confirmation_missing")
    return blockers


@transaction.atomic
def confirm_completion(*, deal: Deal, user, ip=None) -> Deal:
    """Record one party's confirmation. The deal completes only when completion_blockers() is empty."""
    deal = Deal.objects.select_for_update().select_related("listing").get(pk=deal.pk)
    access = _assert_participant(deal=deal, user=user)
    if deal.status != DealStatus.REGISTRATION:
        raise InvalidTransitionError("Подтвердить завершение можно только на этапе регистрации.")

    role = ParticipantRole.BUYER if access == DealAccess.BUYER else ParticipantRole.SELLER
    DealCompletionConfirmation.objects.get_or_create(deal=deal, role=role, defaults={"user": user})
    record_activity(deal=deal, actor=user, action="completion.confirmed", payload={"role": role})

    if not completion_blockers(deal):
        deal.status = DealStatus.COMPLETED
        deal.completed_at = timezone.now()
        deal.save(update_fields=["status", "completed_at", "updated_at"])
        deal.listing.status = ListingStatus.SOLD
        deal.listing.save(update_fields=["status", "updated_at"])
        record_activity(deal=deal, actor=user, action="deal.completed")
        _create_platform_fees(deal)
        audit.record(action="deal.completed", entity_type="deal", entity_id=deal.pk, actor=user, ip=ip)
        _notify_parties(deal, user, title="Сделка завершена", body="Сделка успешно завершена.")
    return deal


def _notify_parties(deal: Deal, actor, *, title: str, body: str):
    for user in (deal.buyer, deal.seller):
        if user.pk != getattr(actor, "pk", None):
            notify_user(user=user, kind="deal.status_changed", title=title, body=body,
                             data={"deal_id": str(deal.pk)})


# ---------------------------------------------------------------- payments

CANCEL_FAULTS = ("BUYER", "SELLER", "NONE")
DEPOSIT_RATE = Decimal("0.01")
DEPOSIT_PERIOD = timedelta(days=1)
PLATFORM_FEE_RATE = Decimal("0.003")
PLATFORM_FEE_MIN = Decimal("100000")
PLATFORM_FEE_MAX = Decimal("500000")
# Kinds that stop working once a deal is cancelled or completed. Fees and returns keep working.
_CLOSED_DEAL_BLOCKED_KINDS = (PaymentKind.DEPOSIT, PaymentKind.FULL_PAYMENT)


def deposit_for(price: Decimal) -> Decimal:
    return (price * DEPOSIT_RATE).quantize(Decimal("0.01"))


def platform_fee_for(price: Decimal) -> Decimal:
    """Each party pays 0.3% of the price, but never less than 100 000 and never more than 500 000 tenge."""
    fee = (price * PLATFORM_FEE_RATE).quantize(Decimal("0.01"))
    return min(max(fee, PLATFORM_FEE_MIN), PLATFORM_FEE_MAX)


def _active_payment(deal: Deal, kind: str):
    return deal.payments.filter(kind=kind).exclude(status=PaymentStatus.CANCELLED).order_by("-created_at").first()


def _create_obligation(*, deal: Deal, kind: str, payer, payee, amount: Decimal) -> DealPayment:
    payment = DealPayment.objects.create(deal=deal, kind=kind, payer=payer, payee=payee, amount=amount,
                                         status=PaymentStatus.OBLIGATION)
    record_activity(deal=deal, actor=None, action="payment.created",
                    payload={"kind": kind, "amount": str(amount)})
    return payment


def _ensure_deposit(*, deal: Deal, terms) -> None:
    """Called when both parties accept terms. The buyer owes 1% of the price within one day."""
    deposit = _active_payment(deal, PaymentKind.DEPOSIT)
    if deposit is None:
        _create_obligation(deal=deal, kind=PaymentKind.DEPOSIT, payer=deal.buyer, payee=deal.seller,
                           amount=deposit_for(terms.price))
    elif deposit.status == PaymentStatus.OBLIGATION:
        deposit.amount = deposit_for(terms.price)
        deposit.save(update_fields=["amount", "updated_at"])
    else:
        return  # Already claimed or confirmed: the amount stays as agreed.
    deal.deposit_due_at = timezone.now() + DEPOSIT_PERIOD
    deal.save(update_fields=["deposit_due_at", "updated_at"])
    notify_user(user=deal.buyer, kind="payment.deposit_due", title="Внесите задаток",
                body="Задаток нужно внести в течение одного дня, иначе сделка сорвётся.",
                data={"deal_id": str(deal.pk)})


def _ensure_full_payment(deal: Deal) -> None:
    if _active_payment(deal, PaymentKind.FULL_PAYMENT) is not None:
        return
    price = deal.current_terms.price
    deposit = _active_payment(deal, PaymentKind.DEPOSIT)
    credited = deposit.amount if deposit and deposit.status == PaymentStatus.CONFIRMED else Decimal("0")
    _create_obligation(deal=deal, kind=PaymentKind.FULL_PAYMENT, payer=deal.buyer, payee=deal.seller,
                       amount=price - credited)


def _create_platform_fees(deal: Deal) -> None:
    fee = platform_fee_for(deal.current_terms.price)
    for payer in (deal.buyer, deal.seller):
        _create_obligation(deal=deal, kind=PaymentKind.PLATFORM_FEE, payer=payer, payee=None, amount=fee)


def _settle_deposit_on_cancel(*, deal: Deal, fault: str) -> None:
    """Seller's fault: double return. Neutral: deposit returned once. Buyer's fault: the seller keeps it."""
    deal.payments.filter(kind__in=[PaymentKind.DEPOSIT, PaymentKind.FULL_PAYMENT],
                         status__in=[PaymentStatus.OBLIGATION, PaymentStatus.CLAIMED]).update(
        status=PaymentStatus.CANCELLED)
    deposit = _active_payment(deal, PaymentKind.DEPOSIT)
    if deposit is None or deposit.status != PaymentStatus.CONFIRMED:
        return
    if fault == "SELLER":
        _create_obligation(deal=deal, kind=PaymentKind.DEPOSIT_RETURN, payer=deal.seller, payee=deal.buyer,
                           amount=deposit.amount * 2)
    elif fault == "NONE":
        _create_obligation(deal=deal, kind=PaymentKind.DEPOSIT_RETURN, payer=deal.seller, payee=deal.buyer,
                           amount=deposit.amount)


def _payment_for_deal(*, deal: Deal, payment_id) -> DealPayment:
    try:
        return DealPayment.objects.select_for_update().select_related("deal").get(pk=payment_id, deal=deal)
    except DealPayment.DoesNotExist as exc:
        raise NotFoundError("Платёж не найден.") from exc


def _assert_payment_open(*, payment: DealPayment, user) -> None:
    deal = payment.deal
    if deal.status == DealStatus.DISPUTED and not user.is_admin_user:
        raise InvalidTransitionError("Сделка в споре: платежи заморожены.", code="deal_disputed")
    if payment.kind in _CLOSED_DEAL_BLOCKED_KINDS and deal.is_terminal and not user.is_admin_user:
        raise InvalidTransitionError("Сделка уже закрыта.", code="deal_closed")


@transaction.atomic
def claim_payment(*, deal: Deal, payment_id, user, receipt_document, ip=None) -> DealPayment:
    payment = _payment_for_deal(deal=deal, payment_id=payment_id)
    _assert_payment_open(payment=payment, user=user)
    if payment.payer_id != user.pk:
        raise PermissionDeniedError("Оплату отмечает плательщик.")
    if payment.status != PaymentStatus.OBLIGATION:
        raise InvalidTransitionError("Эта оплата уже отмечена или подтверждена.")
    if receipt_document.deal_id != deal.pk:
        raise DomainError("Квитанция должна быть загружена в документы этой сделки.", code="receipt_not_in_deal")
    if payment.kind == PaymentKind.DEPOSIT and deal.deposit_due_at and timezone.now() > deal.deposit_due_at:
        raise InvalidTransitionError("Срок внесения задатка истёк.", code="deposit_deadline_passed")

    payment.status = PaymentStatus.CLAIMED
    payment.receipt_document = receipt_document
    payment.claimed_at = timezone.now()
    payment.save(update_fields=["status", "receipt_document", "claimed_at", "updated_at"])
    record_activity(deal=deal, actor=user, action="payment.claimed", payload={"kind": payment.kind})
    audit.record(action="payment.claimed", entity_type="deal", entity_id=deal.pk, actor=user,
                 metadata={"payment": str(payment.pk), "kind": payment.kind}, ip=ip)
    if payment.payee_id:
        notify_user(user=payment.payee, kind="payment.claimed", title="Оплата отмечена",
                    body="Проверьте квитанцию и подтвердите получение.", data={"deal_id": str(deal.pk)})
    return payment


@transaction.atomic
def confirm_payment(*, deal: Deal, payment_id, user, ip=None) -> DealPayment:
    payment = _payment_for_deal(deal=deal, payment_id=payment_id)
    _assert_payment_open(payment=payment, user=user)
    if payment.payee_id is None:
        if not user.is_admin_user:
            raise PermissionDeniedError("Комиссию подтверждает администратор.")
    elif payment.payee_id != user.pk and not user.is_admin_user:
        raise PermissionDeniedError("Получение подтверждает получатель платежа.")
    if payment.status != PaymentStatus.CLAIMED:
        raise InvalidTransitionError("Сначала плательщик отметит оплату с квитанцией.")

    now = timezone.now()
    payment.status = PaymentStatus.CONFIRMED
    payment.confirmed_at = now
    payment.confirmed_by = user
    payment.save(update_fields=["status", "confirmed_at", "confirmed_by", "updated_at"])
    if payment.kind == PaymentKind.DEPOSIT:
        deal.deposit_confirmed_at = now
        deal.save(update_fields=["deposit_confirmed_at", "updated_at"])
    record_activity(deal=deal, actor=user, action="payment.confirmed", payload={"kind": payment.kind})
    audit.record(action="payment.confirmed", entity_type="deal", entity_id=deal.pk, actor=user,
                 metadata={"payment": str(payment.pk), "kind": payment.kind}, ip=ip)
    return payment


def expire_overdue_deposits() -> int:
    """Cancel deals whose deposit was not claimed within the deadline. Runs every 15 minutes via Celery beat."""
    now = timezone.now()
    candidate_ids = list(Deal.objects.filter(
        status=DealStatus.TERMS_AGREEMENT, deposit_due_at__lte=now, deposit_confirmed_at__isnull=True,
    ).values_list("pk", flat=True))

    count = 0
    for deal_id in candidate_ids:
        with transaction.atomic():
            deal = Deal.objects.select_for_update().select_related("listing").get(pk=deal_id)
            deposit = _active_payment(deal, PaymentKind.DEPOSIT)
            # A claimed deposit is waiting for the seller; it is not missed.
            if deal.status != DealStatus.TERMS_AGREEMENT or deposit is None or deposit.status != PaymentStatus.OBLIGATION:
                continue
            reason = "Задаток не внесён в срок."
            deal.status = DealStatus.CANCELLED
            deal.cancel_reason = reason
            deal.cancelled_at = now
            deal.listing.status = ListingStatus.ACTIVE
            deal.listing.save(update_fields=["status", "updated_at"])
            deal.save()
            deposit.status = PaymentStatus.CANCELLED
            deposit.save(update_fields=["status", "updated_at"])
            record_activity(deal=deal, actor=None, action="deal.cancelled", payload={"reason": reason})
            audit.record(action="deal.deposit_expired", entity_type="deal", entity_id=deal.pk,
                         metadata={"deposit_due_at": deal.deposit_due_at.isoformat()})
            for party in (deal.buyer, deal.seller):
                notify_user(user=party, kind="deal.cancelled", title="Сделка отменена", body=reason,
                            data={"deal_id": str(deal.pk)})
            count += 1
    return count


@transaction.atomic
def save_dispute_proposal(*, deal: Deal, user, fault: str, comment: str = "") -> DisputeProposal:
    access = _assert_participant(deal=deal, user=user)
    if deal.status != DealStatus.DISPUTED:
        raise InvalidTransitionError("Предложение можно оставить только в споре.")
    if fault not in CANCEL_FAULTS:
        raise DomainError("Укажите, кто виноват: покупатель, продавец или никто.", code="fault_required")
    role = ParticipantRole.BUYER if access == DealAccess.BUYER else ParticipantRole.SELLER
    proposal, _ = DisputeProposal.objects.update_or_create(
        deal=deal, user=user, defaults={"role": role, "fault": fault, "comment": comment[:500]})
    record_activity(deal=deal, actor=user, action="dispute.proposal", payload={"fault": fault})
    return proposal
