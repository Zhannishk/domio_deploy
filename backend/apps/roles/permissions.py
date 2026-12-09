from rest_framework.permissions import BasePermission

from apps.roles.models import RoleCode
from apps.roles.services import user_role_codes


class HasRole(BasePermission):
    """Base for role checks. Subclasses set `required_roles` (any one of them is enough)."""

    required_roles: set[str] = set()

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if RoleCode.ADMIN in user_role_codes(user):
            return True
        return bool(user_role_codes(user) & set(self.required_roles))


class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and RoleCode.ADMIN in user_role_codes(user))


class IsSellerLike(HasRole):
    required_roles = {RoleCode.SELLER, RoleCode.REALTOR}


class IsBuyer(HasRole):
    required_roles = {RoleCode.BUYER}


class IsProfessional(HasRole):
    required_roles = {RoleCode.LAWYER, RoleCode.APPRAISER, RoleCode.NOTARY}
