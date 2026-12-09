from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit import services as audit
from apps.common.exceptions import ConflictError, DomainError, InvalidTransitionError, PermissionDeniedError
from apps.deals.access import DealAccess, deal_access_for
from apps.deals.models import Deal, TERMINAL_DEAL_STATUSES
from apps.notifications.services import notify
from apps.professionals.models import (
    AssignmentStatus,
    InvitationStatus,
    ProfessionalAssignment,
    ProfessionalInvitation,
    ProfessionalProfile,
    ProfessionalStatus,
)
from apps.roles.services import grant_role, revoke_role


# ---------------------------------------------------------------- profiles and verification


@transaction.atomic
def save_profile(*, user, data: dict, ip=None) -> ProfessionalProfile:
    """Create or update a profile. Editing a VERIFIED profile returns it to PENDING for re-review."""
    profile = ProfessionalProfile.objects.select_for_update().filter(user=user).first()
    if profile is None:
        category = data.pop("category", None)
        if not category:
            raise DomainError("Выберите категорию специалиста.", code="category_required")
        profile = ProfessionalProfile.objects.create(user=user, category=category, **data)
        audit.record(action="professional.profile_created", entity_type="professional", entity_id=profile.pk, actor=user, ip=ip)
        return profile

    if "category" in data and data["category"] != profile.category:
        raise DomainError("Категорию изменить нельзя. Создайте новую заявку через поддержку.", code="category_locked")
    data.pop("category", None)
    changed = False
    for key, value in data.items():
        if getattr(profile, key) != value:
            setattr(profile, key, value)
            changed = True
    if changed and profile.status == ProfessionalStatus.VERIFIED:
        profile.status = ProfessionalStatus.PENDING
        profile.status_reason = "Профиль изменён и отправлен на повторную проверку."
    if changed:
        profile.save()
        audit.record(action="professional.profile_updated", entity_type="professional", entity_id=profile.pk, actor=user, ip=ip)
    return profile


@transaction.atomic
def review_profile(*, profile: ProfessionalProfile, admin, status: str, reason: str = "", ip=None) -> ProfessionalProfile:
    if not admin.is_admin_user:
        raise PermissionDeniedError("Требуются права администратора.")
    if status not in (ProfessionalStatus.VERIFIED, ProfessionalStatus.REJECTED, ProfessionalStatus.SUSPENDED):
        raise DomainError("Недопустимый статус.", code="invalid_status")
    if status in (ProfessionalStatus.REJECTED, ProfessionalStatus.SUSPENDED) and not reason.strip():
        raise DomainError("Укажите причину.", code="reason_required")

    profile = ProfessionalProfile.objects.select_for_update().select_related("user").get(pk=profile.pk)
    if status == ProfessionalStatus.VERIFIED and not profile.qualification_documents.exists():
        raise DomainError("Нельзя подтвердить специалиста без квалификационных документов.", code="documents_required")
    profile.status = status
    profile.status_reason = reason[:500]
    profile.reviewed_by = admin
    profile.save(update_fields=["status", "status_reason", "reviewed_by", "updated_at"])

    role_code = profile.category
    if status == ProfessionalStatus.VERIFIED:
        grant_role(user=profile.user, code=role_code, granted_by=admin, ip=ip)
    else:
        # Suspension or rejection removes the professional role and therefore marketplace authority.
        revoke_role(user=profile.user, code=role_code, revoked_by=admin, ip=ip)
        if status == ProfessionalStatus.SUSPENDED:
            _revoke_all_assignments(profile=profile, by=admin, ip=ip)

    audit.record(action=f"professional.{status.lower()}", entity_type="professional", entity_id=profile.pk,
                 actor=admin, metadata={"reason": reason[:200]}, ip=ip)
    notify(user=profile.user, kind="other", title="Статус профиля специалиста",
           body=f"Новый статус: {status}.", data={"professional_id": str(profile.pk)})
    return profile


def _revoke(*, assignment: ProfessionalAssignment, by, ip=None, reason: str = ""):
    """Revoke access and close the invitation, so the professional can be invited again later.
    The assignment row is kept as history."""
    assignment.status = AssignmentStatus.REVOKED
    assignment.revoked_at = timezone.now()
    assignment.revoked_by = by
    assignment.save(update_fields=["status", "revoked_at", "revoked_by", "updated_at"])
    invitation = assignment.invitation
    invitation.status = InvitationStatus.CANCELLED
    invitation.save(update_fields=["status", "updated_at"])
    audit.record(action="assignment.revoked", entity_type="deal", entity_id=assignment.deal_id, actor=by,
                 metadata={"professional_id": str(assignment.professional_id), "reason": reason}, ip=ip)


def _revoke_all_assignments(*, profile, by, ip=None):
    live = ProfessionalAssignment.objects.filter(
        professional=profile, status__in=[AssignmentStatus.PENDING_APPROVAL, AssignmentStatus.ACTIVE]
    ).select_related("invitation")
    for assignment in live:
        _revoke(assignment=assignment, by=by, ip=ip, reason="professional_suspended")


@transaction.atomic
def add_qualification_document(*, user, upload, ip=None):
    from apps.documents.storage import get_storage
    from apps.professionals.models import ProfessionalQualificationDocument
    import uuid as _uuid

    profile = ProfessionalProfile.objects.select_for_update().filter(user=user).first()
    if profile is None:
        raise DomainError("Сначала заполните профиль специалиста.", code="profile_required")
    key = f"qualification/{profile.pk}/{_uuid.uuid4()}"
    get_storage().put(key, upload.data, upload.content_type)
    doc = ProfessionalQualificationDocument.objects.create(
        profile=profile,
        storage_key=key,
        original_filename=upload.filename,
        content_type=upload.content_type,
        size_bytes=len(upload.data),
        sha256=upload.sha256,
    )
    audit.record(action="professional.qualification_uploaded", entity_type="professional", entity_id=profile.pk,
                 actor=user, ip=ip)
    return doc


def _assert_verified(profile: ProfessionalProfile):
    if profile.status != ProfessionalStatus.VERIFIED:
        raise ConflictError("Специалист ещё не подтверждён DOMIO.", code="professional_not_verified")


# ---------------------------------------------------------------- invitations


@transaction.atomic
def invite_professional(*, deal: Deal, actor, professional: ProfessionalProfile, message: str = "", ip=None) -> ProfessionalInvitation:
    access = deal_access_for(user=actor, deal=deal)
    if access not in (DealAccess.BUYER, DealAccess.SELLER):
        raise PermissionDeniedError("Приглашать специалистов могут стороны сделки.")
    if deal.status in TERMINAL_DEAL_STATUSES:
        raise InvalidTransitionError("Сделка уже закрыта.")
    _assert_verified(professional)
    if professional.user_id in (deal.buyer_id, deal.seller_id):
        raise DomainError("Нельзя пригласить участника сделки.", code="self_invitation")

    try:
        with transaction.atomic():
            invitation = ProfessionalInvitation.objects.create(
                deal=deal, professional=professional, invited_by=actor, message=message[:500]
            )
    except IntegrityError as exc:
        raise ConflictError("Этот специалист уже приглашён в сделку.", code="already_invited") from exc

    audit.record(action="invitation.sent", entity_type="deal", entity_id=deal.pk, actor=actor,
                 metadata={"professional_id": str(professional.pk)}, ip=ip)
    notify(user=professional.user, kind="professional.invitation", title="Приглашение в сделку",
           body="Вас пригласили участвовать в сделке.", data={"deal_id": str(deal.pk), "invitation_id": str(invitation.pk)})
    return invitation


@transaction.atomic
def respond_to_invitation(*, invitation: ProfessionalInvitation, professional_user, accept: bool, ip=None) -> ProfessionalInvitation:
    invitation = ProfessionalInvitation.objects.select_for_update().select_related("professional", "deal").get(pk=invitation.pk)
    if invitation.professional.user_id != professional_user.pk:
        raise PermissionDeniedError("Это приглашение адресовано другому специалисту.")
    if invitation.status != InvitationStatus.SENT:
        raise InvalidTransitionError("Приглашение уже обработано.")
    _assert_verified(invitation.professional)

    invitation.responded_at = timezone.now()
    if not accept:
        invitation.status = InvitationStatus.DECLINED
        invitation.save(update_fields=["status", "responded_at", "updated_at"])
        audit.record(action="invitation.declined", entity_type="deal", entity_id=invitation.deal_id, actor=professional_user, ip=ip)
        notify(user=invitation.invited_by, kind="professional.response", title="Специалист отказался",
               body="Приглашение в сделку отклонено.", data={"deal_id": str(invitation.deal_id)})
        return invitation

    invitation.status = InvitationStatus.ACCEPTED
    invitation.save(update_fields=["status", "responded_at", "updated_at"])
    ProfessionalAssignment.objects.create(deal=invitation.deal, professional=invitation.professional, invitation=invitation)
    audit.record(action="invitation.accepted", entity_type="deal", entity_id=invitation.deal_id, actor=professional_user, ip=ip)
    for party in (invitation.deal.buyer, invitation.deal.seller):
        notify(user=party, kind="professional.response", title="Специалист принял приглашение",
               body="Подтвердите участие специалиста в сделке.", data={"deal_id": str(invitation.deal_id)})
    return invitation


@transaction.atomic
def approve_assignment(*, assignment: ProfessionalAssignment, user, ip=None) -> ProfessionalAssignment:
    assignment = ProfessionalAssignment.objects.select_for_update().select_related("deal", "professional").get(pk=assignment.pk)
    access = deal_access_for(user=user, deal=assignment.deal)
    if access not in (DealAccess.BUYER, DealAccess.SELLER):
        raise PermissionDeniedError("Одобрять специалистов могут стороны сделки.")
    if assignment.status != AssignmentStatus.PENDING_APPROVAL:
        raise InvalidTransitionError("Назначение уже не ожидает одобрения.")

    now = timezone.now()
    if access == DealAccess.BUYER:
        if assignment.buyer_approved_at is None:
            assignment.buyer_approved_at = now
    elif assignment.seller_approved_at is None:
        assignment.seller_approved_at = now

    if assignment.buyer_approved_at and assignment.seller_approved_at:
        assignment.status = AssignmentStatus.ACTIVE
        assignment.activated_at = now
        audit.record(action="assignment.activated", entity_type="deal", entity_id=assignment.deal_id, actor=user,
                     metadata={"professional_id": str(assignment.professional_id)}, ip=ip)
        for party in (assignment.deal.buyer, assignment.deal.seller, assignment.professional.user):
            notify(user=party, kind="professional.approved", title="Специалист подтверждён сторонами",
                   body="Специалист получил доступ к документам сделки.", data={"deal_id": str(assignment.deal_id)})
    else:
        audit.record(action="assignment.approved_by_party", entity_type="deal", entity_id=assignment.deal_id, actor=user,
                     metadata={"role": access}, ip=ip)
    assignment.save()
    return assignment


@transaction.atomic
def revoke_assignment(*, assignment: ProfessionalAssignment, user, ip=None) -> ProfessionalAssignment:
    assignment = ProfessionalAssignment.objects.select_for_update().select_related("deal").get(pk=assignment.pk)
    access = deal_access_for(user=user, deal=assignment.deal)
    if access not in (DealAccess.BUYER, DealAccess.SELLER) and not user.is_admin_user:
        raise PermissionDeniedError("Отозвать доступ могут стороны сделки или администратор.")
    if assignment.status == AssignmentStatus.REVOKED:
        raise InvalidTransitionError("Доступ уже отозван.")

    _revoke(assignment=assignment, by=user, ip=ip)
    assignment.refresh_from_db()
    notify(user=assignment.professional.user, kind="professional.response", title="Доступ к сделке отозван",
           body="Доступ к сделке закрыт.", data={"deal_id": str(assignment.deal_id)})
    return assignment


def search_professionals(queryset, params):
    category = params.get("category")
    city = params.get("city")
    query = params.get("q")
    if category:
        queryset = queryset.filter(category=category)
    if city:
        queryset = queryset.filter(city__iexact=city)
    if query:
        from django.db.models import Q

        queryset = queryset.filter(
            Q(display_name__icontains=query) | Q(specializations__icontains=query) | Q(description__icontains=query)
        )
    return queryset
