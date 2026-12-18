import pytest

from apps.roles.models import Role, RoleCode, UserRole
from apps.roles.services import grant_role, user_has_role

pytestmark = pytest.mark.django_db


def test_role_catalogue_is_seeded():
    assert set(Role.objects.values_list("code", flat=True)) == set(RoleCode.values)


def test_user_can_hold_multiple_roles(make_user):
    user = make_user(roles=(RoleCode.BUYER, RoleCode.SELLER, RoleCode.REALTOR))
    assert user_has_role(user, RoleCode.BUYER)
    assert user_has_role(user, RoleCode.SELLER)
    assert user_has_role(user, RoleCode.REALTOR)
    assert not user_has_role(user, RoleCode.ADMIN)


def test_grant_is_idempotent(make_user):
    user = make_user(roles=(RoleCode.BUYER,))
    grant_role(user=user, code=RoleCode.BUYER, granted_by=None)
    assert UserRole.objects.filter(user=user, role__code="BUYER").count() == 1


def test_non_admin_cannot_access_admin_api(as_user, make_user):
    client = as_user(make_user(roles=(RoleCode.BUYER, RoleCode.SELLER)))
    assert client.get("/api/v1/admin-api/moderation/listings/").status_code == 403
    assert client.get("/api/v1/admin-api/audit-logs/").status_code == 403
    assert client.get("/api/v1/admin-api/users/").status_code == 403


def test_admin_can_access_admin_api(as_user, admin):
    client = as_user(admin)
    assert client.get("/api/v1/admin-api/moderation/listings/").status_code == 200


def test_role_assignment_endpoint_requires_admin(as_user, make_user):
    buyer = make_user(roles=(RoleCode.BUYER,))
    target = make_user(roles=(RoleCode.BUYER,))
    client = as_user(buyer)
    response = client.post(f"/api/v1/admin-api/users/{target.pk}/roles/", {"code": "ADMIN"}, format="json")
    assert response.status_code == 403
    target.refresh_from_db()
    assert not target.is_admin_user


def test_admin_can_assign_professional_role(as_user, admin, make_user):
    target = make_user(roles=(RoleCode.BUYER,))
    client = as_user(admin)
    response = client.post(f"/api/v1/admin-api/users/{target.pk}/roles/", {"code": "LAWYER"}, format="json")
    assert response.status_code == 201
    assert user_has_role(target, RoleCode.LAWYER)


def test_admin_cannot_revoke_own_admin_role(as_user, admin):
    client = as_user(admin)
    response = client.delete(f"/api/v1/admin-api/users/{admin.pk}/roles/?code=ADMIN")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "self_admin_revoke"
    assert user_has_role(admin, RoleCode.ADMIN)
