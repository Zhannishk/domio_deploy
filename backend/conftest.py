import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User
from apps.listings.models import Listing, ListingStatus, ModerationStatus, PublisherType, VerificationStatus
from apps.properties.models import OwnershipStatus, Property, PropertyOwnership, RepresentationStatus
from apps.roles.models import RoleCode
from apps.roles.services import grant_role

PASSWORD = "StrongPassw0rd!"


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def make_user(db):
    def _make(email=None, roles=(RoleCode.BUYER,), full_name="Тест Пользователь"):
        email = email or f"user-{uuid.uuid4().hex[:8]}@example.test"
        user = User.objects.create_user(email=email, password=PASSWORD, full_name=full_name)
        for code in roles:
            grant_role(user=user, code=code, granted_by=None)
        return user

    return _make


@pytest.fixture
def as_user(api):
    """Return an APIClient authenticated as the given user, via a real JWT."""

    def _as(user):
        token = str(RefreshToken.for_user(user).access_token)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        return client

    return _as


@pytest.fixture
def admin(make_user):
    return make_user(roles=(RoleCode.ADMIN,))


@pytest.fixture
def make_listing(db):
    """Create a verified, active, approved listing owned by `seller` with verified ownership."""

    def _make(seller, price="50000000.00", status=ListingStatus.ACTIVE):
        prop = Property.objects.create(
            district="Алмалинский район", address=f"ул. Тестовая {uuid.uuid4().hex[:4]}", rooms=2,
            total_area=Decimal("64.00"), floor=3, total_floors=9,
        )
        PropertyOwnership.objects.create(property=prop, owner=seller, status=OwnershipStatus.VERIFIED)
        return Listing.objects.create(
            property=prop,
            publisher=seller,
            publisher_type=PublisherType.OWNER,
            contact_person="Контакт",
            contact_phone="+77000000000",
            price=Decimal(price),
            description="Описание объекта",
            status=status,
            verification_status=VerificationStatus.VERIFIED,
            moderation_status=ModerationStatus.APPROVED,
            published_at=timezone.now(),
            expires_at=timezone.now() + timedelta(days=60),
        )

    return _make


__all__ = ["PASSWORD", "RepresentationStatus"]
