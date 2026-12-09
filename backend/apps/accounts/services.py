from django.db import transaction
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User
from apps.audit import services as audit
from apps.common.exceptions import DomainError
from apps.roles.models import SELF_ASSIGNABLE_ROLE_CODES
from apps.roles.services import grant_role


@transaction.atomic
def register_user(*, email: str, password: str, full_name: str, requested_roles: list[str], ip=None,
                  professional_category: str | None = None) -> User:
    """Create an account. Only self-assignable roles are granted here; professional and admin roles
    come from verification or an admin, never from the registration payload. A professional application
    creates a PENDING profile, and the role is granted only when an administrator verifies it."""
    if User.objects.filter(email__iexact=email).exists():
        raise DomainError("Пользователь с таким email уже зарегистрирован.", code="email_taken")

    disallowed = set(requested_roles) - SELF_ASSIGNABLE_ROLE_CODES
    if disallowed:
        raise DomainError(
            "Выбраны недоступные при регистрации роли.",
            code="role_not_self_assignable",
            details={"roles": sorted(disallowed)},
        )

    user = User.objects.create_user(email=email, password=password, full_name=full_name)
    for code in sorted(set(requested_roles) | {"BUYER"}):
        grant_role(user=user, code=code, granted_by=None, ip=ip)
    audit.record(action="user.registered", entity_type="user", entity_id=user.pk, actor=user, ip=ip)

    if professional_category:
        from apps.professionals.models import ProfessionalProfile

        profile = ProfessionalProfile.objects.create(
            user=user, category=professional_category, display_name=full_name,
        )
        audit.record(action="professional.applied", entity_type="professional", entity_id=profile.pk,
                     actor=user, metadata={"category": professional_category}, ip=ip)
    return user


def issue_tokens(user: User) -> dict:
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


def update_profile(*, user: User, data: dict, ip=None) -> User:
    changed = []
    for field in ("full_name", "phone"):
        if field in data and getattr(user, field) != data[field]:
            setattr(user, field, data[field])
            changed.append(field)
    if changed:
        user.save(update_fields=[*changed, "updated_at"])
        audit.record(action="user.profile_updated", entity_type="user", entity_id=user.pk, actor=user,
                     metadata={"fields": changed}, ip=ip)
    return user


def set_account_active(*, target: User, active: bool, actor, reason: str = "", ip=None) -> User:
    if target.pk == actor.pk and not active:
        raise DomainError("Нельзя заблокировать собственный аккаунт.", code="self_suspend")
    target.is_active = active
    target.suspended_reason = "" if active else reason[:255]
    target.save(update_fields=["is_active", "suspended_reason", "updated_at"])
    audit.record(
        action="user.activated" if active else "user.suspended",
        entity_type="user",
        entity_id=target.pk,
        actor=actor,
        metadata={"reason": reason} if not active else {},
        ip=ip,
    )
    return target
