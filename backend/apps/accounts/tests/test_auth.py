import pytest

from apps.accounts.models import User
from apps.roles.models import RoleCode
PASSWORD = "StrongPassw0rd!"

pytestmark = pytest.mark.django_db


def test_registration_creates_user_with_buyer_role(api):
    response = api.post("/api/v1/auth/register/", {
        "email": "new.buyer@example.test",
        "password": "AnotherStrong1!",
        "full_name": "Новый Покупатель",
        "roles": [],
    }, format="json")
    assert response.status_code == 201
    body = response.json()
    assert body["user"]["roles"] == ["BUYER"]
    assert "access" in body and "refresh" in body


def test_registration_rejects_privileged_roles(api):
    response = api.post("/api/v1/auth/register/", {
        "email": "sneaky@example.test",
        "password": "AnotherStrong1!",
        "full_name": "Попытка",
        "roles": ["ADMIN"],
    }, format="json")
    assert response.status_code == 400
    assert response.json()["error"]["code"] in {"validation_error", "role_not_self_assignable"}
    assert not User.objects.filter(email="sneaky@example.test").exists()


def test_registration_rejects_duplicate_email(api, make_user):
    make_user(email="dup@example.test")
    response = api.post("/api/v1/auth/register/", {
        "email": "dup@example.test", "password": "AnotherStrong1!", "full_name": "Дубль",
    }, format="json")
    assert response.status_code == 400


def test_registration_rejects_weak_password(api):
    response = api.post("/api/v1/auth/register/", {
        "email": "weak@example.test", "password": "short", "full_name": "Слабый",
    }, format="json")
    assert response.status_code == 400


def test_login_returns_tokens_and_user(api, make_user):
    make_user(email="login@example.test")
    response = api.post("/api/v1/auth/login/", {"email": "login@example.test", "password": PASSWORD}, format="json")
    assert response.status_code == 200
    body = response.json()
    assert body["access"] and body["refresh"]
    assert body["user"]["email"] == "login@example.test"


def test_login_with_wrong_password_fails(api, make_user):
    make_user(email="wrong@example.test")
    response = api.post("/api/v1/auth/login/", {"email": "wrong@example.test", "password": "nope"}, format="json")
    assert response.status_code == 401


def test_refresh_rotates_token(api, make_user):
    make_user(email="refresh@example.test")
    tokens = api.post("/api/v1/auth/login/", {"email": "refresh@example.test", "password": PASSWORD},
                      format="json").json()
    response = api.post("/api/v1/auth/refresh/", {"refresh": tokens["refresh"]}, format="json")
    assert response.status_code == 200
    assert response.json()["access"]


def test_logout_blacklists_refresh_token(as_user, api, make_user):
    user = make_user(email="logout@example.test")
    tokens = api.post("/api/v1/auth/login/", {"email": "logout@example.test", "password": PASSWORD},
                      format="json").json()
    client = as_user(user)
    response = client.post("/api/v1/auth/logout/", {"refresh": tokens["refresh"]}, format="json")
    assert response.status_code == 204
    reuse = api.post("/api/v1/auth/refresh/", {"refresh": tokens["refresh"]}, format="json")
    assert reuse.status_code == 401


def test_unauthorized_request_is_rejected(api):
    response = api.get("/api/v1/auth/me/")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


def test_me_returns_roles_and_profile_edit_works(as_user, make_user):
    user = make_user(roles=(RoleCode.BUYER, RoleCode.SELLER))
    client = as_user(user)
    me = client.get("/api/v1/auth/me/").json()
    assert set(me["roles"]) == {"BUYER", "SELLER"}

    patched = client.patch("/api/v1/auth/me/", {"full_name": "Новое имя", "phone": "+77001112233"}, format="json")
    assert patched.status_code == 200
    user.refresh_from_db()
    assert user.full_name == "Новое имя"


def test_profile_cannot_change_roles_or_email(as_user, make_user):
    user = make_user(roles=(RoleCode.BUYER,))
    client = as_user(user)
    client.patch("/api/v1/auth/me/", {"email": "hacked@example.test", "roles": ["ADMIN"]}, format="json")
    user.refresh_from_db()
    assert user.email != "hacked@example.test"
    assert not user.is_admin_user
