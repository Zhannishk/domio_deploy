"""End-to-end API journey for the MVP's core path, run against the real URL configuration.

Covers: listing → offer → accept → terms approval → tasks → completion confirmation.
"""

from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.listings.models import ListingStatus
from apps.roles.models import RoleCode

pytestmark = pytest.mark.django_db


def test_full_offer_to_completion_journey(make_listing, make_user, as_user):
    seller = make_user(roles=(RoleCode.SELLER,))
    buyer = make_user(roles=(RoleCode.BUYER,))
    listing = make_listing(seller, price="40000000.00")

    buyer_client = as_user(buyer)
    seller_client = as_user(seller)

    offer = buyer_client.post(f"/api/v1/listings/{listing.pk}/offers/",
                              {"proposed_price": "39000000.00", "message": "Здравствуйте"}, format="json")
    assert offer.status_code == 201
    offer_id = offer.json()["id"]

    accepted = seller_client.post(f"/api/v1/offers/{offer_id}/accept/")
    assert accepted.status_code == 201
    deal_id = accepted.json()["id"]

    proposed = buyer_client.post(f"/api/v1/deals/{deal_id}/terms/",
                                 {"price": "39000000.00", "payment_method": "CASH"}, format="json")
    assert proposed.status_code == 201

    terms = buyer_client.get(f"/api/v1/deals/{deal_id}/terms/").json()
    assert len(terms) == 1 and Decimal(terms[0]["price"]) == Decimal("39000000.00")
    terms_id = terms[0]["id"]

    assert buyer_client.post(f"/api/v1/deals/{deal_id}/terms/{terms_id}/approval/",
                             {"approved": True}, format="json").status_code == 200
    assert seller_client.post(f"/api/v1/deals/{deal_id}/terms/{terms_id}/approval/",
                              {"approved": True}, format="json").status_code == 200

    deal = seller_client.get(f"/api/v1/deals/{deal_id}/").json()
    assert deal["current_terms"]["status"] == "ACCEPTED"

    def pay(kind):
        """Buyer uploads a receipt into the deal and claims the payment; the seller confirms receipt."""
        payment = next(p for p in buyer_client.get(f"/api/v1/deals/{deal_id}/payments/").json()
                       if p["kind"] == kind and p["status"] == "OBLIGATION")
        receipt = SimpleUploadedFile(f"{kind.lower()}.pdf", b"%PDF-1.4 synthetic receipt", content_type="application/pdf")
        upload = buyer_client.post(f"/api/v1/deals/{deal_id}/documents/",
                                   {"category": "PAYMENT_RECEIPT", "file": receipt}, format="multipart")
        assert upload.status_code == 201
        assert buyer_client.post(f"/api/v1/deals/{deal_id}/payments/{payment['id']}/claim/",
                                 {"receipt_version_id": upload.json()["id"]}, format="json").status_code == 200
        assert seller_client.post(f"/api/v1/deals/{deal_id}/payments/{payment['id']}/confirm/").status_code == 200

    pay("DEPOSIT")
    for target in ("DOCUMENT_PREPARATION", "PROFESSIONAL_REVIEW", "PAYMENT_PROCESS"):
        assert seller_client.post(f"/api/v1/deals/{deal_id}/transition/", {"status": target},
                                  format="json").status_code == 200
    pay("FULL_PAYMENT")
    assert seller_client.post(f"/api/v1/deals/{deal_id}/transition/", {"status": "REGISTRATION"},
                              format="json").status_code == 200

    tasks = seller_client.get(f"/api/v1/deals/{deal_id}/tasks/").json()
    for task in tasks:
        if task["mandatory"]:
            assert seller_client.post(f"/api/v1/deals/{deal_id}/tasks/{task['id']}/complete/").status_code == 200

    assert buyer_client.post(f"/api/v1/deals/{deal_id}/completion/confirm/").status_code == 200
    final = seller_client.post(f"/api/v1/deals/{deal_id}/completion/confirm/")
    assert final.json()["status"] == "COMPLETED"

    listing.refresh_from_db()
    assert listing.status == ListingStatus.SOLD


def test_direct_status_patch_is_not_allowed(make_listing, make_user, as_user):
    seller = make_user(roles=(RoleCode.SELLER,))
    buyer = make_user(roles=(RoleCode.BUYER,))
    listing = make_listing(seller)
    offer = as_user(buyer).post(f"/api/v1/listings/{listing.pk}/offers/",
                                {"proposed_price": "1000000.00"}, format="json").json()
    accepted = as_user(seller).post(f"/api/v1/offers/{offer['id']}/accept/").json()
    client = as_user(seller)
    response = client.patch(f"/api/v1/deals/{accepted['id']}/", {"status": "COMPLETED"}, format="json")
    assert response.status_code == 405


def test_outsider_sees_404_for_deal(make_listing, make_user, as_user):
    seller = make_user(roles=(RoleCode.SELLER,))
    buyer = make_user(roles=(RoleCode.BUYER,))
    outsider = make_user(roles=(RoleCode.BUYER,))
    listing = make_listing(seller)
    offer = as_user(buyer).post(f"/api/v1/listings/{listing.pk}/offers/",
                                {"proposed_price": "1000000.00"}, format="json").json()
    deal = as_user(seller).post(f"/api/v1/offers/{offer['id']}/accept/").json()
    assert as_user(outsider).get(f"/api/v1/deals/{deal['id']}/").status_code == 404


def test_api_docs_are_served(api):
    assert api.get("/api/v1/schema/").status_code == 200
