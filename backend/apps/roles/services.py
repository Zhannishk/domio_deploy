from django.db import transaction

from apps.audit import services as audit
from apps.common.exceptions import DomainError, NotFoundError
from apps.roles.models import Role, RoleCode, UserRole


def user_role_codes(user) -> set[str]:
    if not user or not user.is_authenticated:
        return set()
    return set(UserRole.objects.filter(user=user).values_list("role__code", flat=True))


def user_has_role(user, code: str) -> bool:
    return code in user_role_codes(user)


@transaction.atomic
def grant_role(*, user, code: str, granted_by, ip=None) -> UserRole:
    role = Role.objects.filter(code=code).first()
    if role is None:
        raise NotFoundError("Роль не найдена.", code="role_not_found")
    link, created = UserRole.objects.get_or_create(user=user, role=role, defaults={"granted_by": granted_by})
    if created:
        audit.record(
            action="role.granted",
            entity_type="user",
            entity_id=user.pk,
            actor=granted_by,
            metadata={"role": code},
            ip=ip,
        )
    return link


@transaction.atomic
def revoke_role(*, user, code: str, revoked_by, ip=None) -> None:
    if code == RoleCode.ADMIN and revoked_by == user:
        raise DomainError("Нельзя снять с себя роль администратора.", code="self_admin_revoke")
    deleted, _ = UserRole.objects.filter(user=user, role__code=code).delete()
    if deleted:
        audit.record(
            action="role.revoked",
            entity_type="user",
            entity_id=user.pk,
            actor=revoked_by,
            metadata={"role": code},
            ip=ip,
        )
