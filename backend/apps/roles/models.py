from django.conf import settings
from django.db import models

from apps.common.models import UUIDTimestampedModel


class RoleCode(models.TextChoices):
    BUYER = "BUYER", "Покупатель"
    SELLER = "SELLER", "Продавец"
    REALTOR = "REALTOR", "Риелтор"
    LAWYER = "LAWYER", "Юрист"
    APPRAISER = "APPRAISER", "Оценщик"
    NOTARY = "NOTARY", "Нотариус"
    ADMIN = "ADMIN", "Администратор"


PROFESSIONAL_ROLE_CODES = {RoleCode.LAWYER, RoleCode.APPRAISER, RoleCode.NOTARY}
SELF_ASSIGNABLE_ROLE_CODES = {RoleCode.BUYER, RoleCode.SELLER, RoleCode.REALTOR}


class Role(UUIDTimestampedModel):
    code = models.CharField(max_length=20, choices=RoleCode.choices, unique=True)
    name = models.CharField(max_length=100)
    permissions = models.ManyToManyField("roles.Permission", blank=True, related_name="roles")

    def __str__(self):
        return self.name


class Permission(UUIDTimestampedModel):
    """Named capability. Checked by backend code; roles are grouped sets of these."""

    code = models.CharField(max_length=80, unique=True)
    description = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return self.code


class UserRole(UUIDTimestampedModel):
    """A user can hold several roles. Revocation deletes the row, and the grant is audited."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="user_roles")
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="user_roles")
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="granted_roles",
    )

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "role"], name="uniq_user_role")]
