import io
from decimal import Decimal

import pytest
from PIL import Image

from apps.listings.models import Listing, ListingStatus, ModerationStatus, VerificationStatus
from apps.roles.models import RoleCode

pytestmark = pytest.mark.django_db


def _listing_payload(**overrides):
    payload = {
        "publisher_type": "OWNER",
        "contact_person": "Айгерим",
        "contact_phone": "+77001112233",
        "price": "45000000.00",
        "currency": "KZT",
        "description": "Светлая квартира",
        "property": {
            "property_type": "APARTMENT",
            "country": "Казахстан",
            "city": "Алматы",
            "district": "Медеуский район",
            "address": "пр. Абая 10",
            "rooms": 2,
            "total_area": "58.30",
            "living_area": "35.00",
            "kitchen_area": "10.00",
            "floor": 4,
            "total_floors": 9,
            "building_year": 2010,
            "building_type": "BRICK",
            "condition": "GOOD",
        },
    }
    payload.update(overrides)
    return payload


def _photo_file():
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), color=(200, 200, 200)).save(buf, format="PNG")
    buf.seek(0)
    buf.name = "photo.png"
    return buf


def test_seller_creates_draft_listing_with_unverified_status(as_user, make_user):
    seller = make_user(roles=(RoleCode.SELLER,))
    response = as_user(seller).post("/api/v1/listings/create/", _listing_payload(), format="json")
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "DRAFT"
    # Publishing alone does not verify the listing.
    assert body["verification_status"] == "UNVERIFIED"


def test_buyer_cannot_create_listing(as_user, make_user):
    buyer = make_user(roles=(RoleCode.BUYER,))
    response = as_user(buyer).post("/api/v1/listings/create/", _listing_payload(), format="json")
    assert response.status_code == 403


def test_edit_draft_listing(as_user, make_user):
    seller = make_user(roles=(RoleCode.SELLER,))
    client = as_user(seller)
    listing_id = client.post("/api/v1/listings/create/", _listing_payload(), format="json").json()["id"]
    response = client.patch(f"/api/v1/listings/{listing_id}/", {"price": "46000000.00"}, format="json")
    assert response.status_code == 200
    assert Decimal(response.json()["price"]) == Decimal("46000000.00")


def test_cannot_submit_without_photo(as_user, make_user):
    seller = make_user(roles=(RoleCode.SELLER,))
    client = as_user(seller)
    listing_id = client.post("/api/v1/listings/create/", _listing_payload(), format="json").json()["id"]
    response = client.post(f"/api/v1/listings/{listing_id}/submit/")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "photos_required"


def test_publish_flow_requires_moderation(as_user, make_user, admin):
    seller = make_user(roles=(RoleCode.SELLER,))
    client = as_user(seller)
    listing_id = client.post("/api/v1/listings/create/", _listing_payload(), format="json").json()["id"]
    upload = client.post(f"/api/v1/listings/{listing_id}/photos/", {"file": _photo_file()}, format="multipart")
    assert upload.status_code == 201

    submitted = client.post(f"/api/v1/listings/{listing_id}/submit/")
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "PENDING_MODERATION"

    # Not visible publicly before approval.
    assert client.get(f"/api/v1/listings/{listing_id}/").json()["status"] == "PENDING_MODERATION"
    public = as_user(make_user(roles=(RoleCode.BUYER,)))
    assert public.get(f"/api/v1/listings/{listing_id}/").status_code == 404

    approved = as_user(admin).post(f"/api/v1/admin-api/moderation/listings/{listing_id}/approve/", {}, format="json")
    assert approved.status_code == 200
    listing = Listing.objects.get(pk=listing_id)
    assert listing.status == ListingStatus.ACTIVE
    assert listing.published_at is not None
    assert listing.expires_at is not None


def test_archive_listing(as_user, make_user):
    seller = make_user(roles=(RoleCode.SELLER,))
    client = as_user(seller)
    listing_id = client.post("/api/v1/listings/create/", _listing_payload(), format="json").json()["id"]
    response = client.post(f"/api/v1/listings/{listing_id}/archive/")
    assert response.status_code == 200
    assert response.json()["status"] == "ARCHIVED"


def test_other_seller_cannot_edit_listing(as_user, make_user):
    owner = make_user(roles=(RoleCode.SELLER,))
    intruder = make_user(roles=(RoleCode.SELLER,))
    listing_id = as_user(owner).post("/api/v1/listings/create/", _listing_payload(), format="json").json()["id"]
    response = as_user(intruder).patch(f"/api/v1/listings/{listing_id}/", {"price": "1.00"}, format="json")
    assert response.status_code in (403, 404)


def test_public_search_and_filters(make_listing, make_user, api):
    seller = make_user(roles=(RoleCode.SELLER,))
    cheap = make_listing(seller, price="20000000.00")
    make_listing(seller, price="90000000.00")
    draft = make_listing(seller, price="30000000.00", status=ListingStatus.DRAFT)
    draft.moderation_status = ModerationStatus.NOT_SUBMITTED
    draft.save()

    response = api.get("/api/v1/listings/", {"price_max": "50000000"})
    assert response.status_code == 200
    ids = [item["id"] for item in response.json()["results"]]
    assert str(cheap.pk) in ids
    assert len(ids) == 1  # expensive one and the draft are excluded

    rooms = api.get("/api/v1/listings/", {"rooms_min": 5}).json()
    assert rooms["count"] == 0


def test_verified_only_filter(make_listing, make_user, api):
    seller = make_user(roles=(RoleCode.SELLER,))
    listing = make_listing(seller)
    listing.verification_status = VerificationStatus.UNVERIFIED
    listing.save()
    assert api.get("/api/v1/listings/", {"verified_only": "true"}).json()["count"] == 0


def test_unverified_listing_never_reported_as_verified(make_listing, make_user, api):
    seller = make_user(roles=(RoleCode.SELLER,))
    listing = make_listing(seller)
    listing.verification_status = VerificationStatus.UNVERIFIED
    listing.save()
    body = api.get(f"/api/v1/listings/{listing.pk}/").json()
    assert body["verification_status"] == "UNVERIFIED"


def test_listing_quota_enforced(as_user, make_user):
    seller = make_user(roles=(RoleCode.SELLER,))
    client = as_user(seller)
    for _ in range(5):
        assert client.post("/api/v1/listings/create/", _listing_payload(), format="json").status_code == 201
    response = client.post("/api/v1/listings/create/", _listing_payload(), format="json")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "listing_quota_exceeded"


def test_decimal_price_stored_precisely(make_listing, make_user):
    seller = make_user(roles=(RoleCode.SELLER,))
    listing = make_listing(seller, price="48500000.50")
    listing.refresh_from_db()
    assert listing.price == Decimal("48500000.50")
