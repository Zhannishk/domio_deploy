import threading
from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connection, connections
from django.utils import timezone

from apps.common.exceptions import ConflictError, InvalidTransitionError, PermissionDeniedError
from apps.deals import services
from apps.deals.models import Deal, DealRequest, DealRequestStatus, DealStatus
from apps.listings.models import Listing, ListingStatus
from apps.roles.models import RoleCode

pytestmark = pytest.mark.django_db


@pytest.fixture
def parties(make_user):
    return {
        "seller": make_user(roles=(RoleCode.SELLER,)),
        "buyer": make_user(roles=(RoleCode.BUYER,)),
        "buyer2": make_user(roles=(RoleCode.BUYER,)),
        "buyer3": make_user(roles=(RoleCode.BUYER,)),
    }


@pytest.fixture
def listing(make_listing, parties):
    return make_listing(parties["seller"], price="50000000.00")


def _offer(listing_obj, buyer, price="48000000.00"):
    return services.create_deal_request(listing_id=listing_obj.pk, buyer=buyer,
                                        proposed_price=Decimal(price), message="Готов на сделку")


# ------------------------------------------------------------------ create / reject / withdraw

def test_buyer_creates_request_on_active_listing(listing, parties):
    req = _offer(listing, parties["buyer"])
    assert req.status == DealRequestStatus.PENDING_SELLER
    assert req.proposed_price == Decimal("48000000.00")
    assert req.expires_at > timezone.now()


def test_cannot_offer_on_own_listing(listing, parties):
    with pytest.raises(Exception) as exc:
        _offer(listing, parties["seller"])
    assert getattr(exc.value, "code", "") == "own_listing"


def test_cannot_offer_on_draft_listing(make_listing, parties):
    draft = make_listing(parties["seller"], status=ListingStatus.DRAFT)
    with pytest.raises(Exception) as exc:
        _offer(draft, parties["buyer"])
    assert getattr(exc.value, "code", "") == "listing_not_active"


def test_same_buyer_cannot_have_two_pending_requests(listing, parties):
    _offer(listing, parties["buyer"])
    with pytest.raises(ConflictError):
        _offer(listing, parties["buyer"], price="47000000.00")


def test_multiple_buyers_can_request_same_listing(listing, parties):
    _offer(listing, parties["buyer"])
    _offer(listing, parties["buyer2"])
    _offer(listing, parties["buyer3"])
    assert DealRequest.objects.filter(listing=listing, status=DealRequestStatus.PENDING_SELLER).count() == 3


def test_seller_rejects_request(listing, parties):
    req = _offer(listing, parties["buyer"])
    services.reject_deal_request(request=req, seller=parties["seller"])
    req.refresh_from_db()
    assert req.status == DealRequestStatus.REJECTED


def test_other_user_cannot_reject(listing, parties, make_user):
    req = _offer(listing, parties["buyer"])
    with pytest.raises(PermissionDeniedError):
        services.reject_deal_request(request=req, seller=parties["buyer2"])


def test_buyer_withdraws_request(listing, parties):
    req = _offer(listing, parties["buyer"])
    services.withdraw_deal_request(request=req, buyer=parties["buyer"])
    req.refresh_from_db()
    assert req.status == DealRequestStatus.WITHDRAWN


def test_other_buyer_cannot_withdraw(listing, parties):
    req = _offer(listing, parties["buyer"])
    with pytest.raises(PermissionDeniedError):
        services.withdraw_deal_request(request=req, buyer=parties["buyer2"])


def test_responding_twice_is_rejected(listing, parties):
    req = _offer(listing, parties["buyer"])
    services.reject_deal_request(request=req, seller=parties["seller"])
    with pytest.raises(InvalidTransitionError):
        services.withdraw_deal_request(request=req, buyer=parties["buyer"])


# ------------------------------------------------------------------ accept

def test_accept_creates_deal_and_closes_other_requests(listing, parties):
    accepted = _offer(listing, parties["buyer"], price="49000000.00")
    other = _offer(listing, parties["buyer2"], price="47000000.00")

    deal = services.accept_deal_request(request_id=accepted.pk, seller=parties["seller"])

    accepted.refresh_from_db()
    other.refresh_from_db()
    listing.refresh_from_db()
    assert deal.status == DealStatus.TERMS_AGREEMENT
    assert accepted.status == DealRequestStatus.ACCEPTED
    assert other.status == DealRequestStatus.UNAVAILABLE
    assert listing.status == ListingStatus.UNDER_DEAL
    # Accepting is an agreement to START the process, so the proposed price is only the initial terms version.
    assert deal.terms_versions.get(version_number=1).price == Decimal("49000000.00")
    assert deal.current_terms is None  # not accepted until both parties approve


def test_accept_creates_participants_and_default_checklist(listing, parties):
    req = _offer(listing, parties["buyer"])
    deal = services.accept_deal_request(request_id=req.pk, seller=parties["seller"])
    roles = set(deal.participants.values_list("role", flat=True))
    assert roles == {"BUYER", "SELLER"}
    assert deal.tasks.count() >= 5


def test_seller_without_verified_authority_cannot_accept(make_listing, parties, make_user):
    from apps.properties.models import PropertyOwnership

    listing_obj = make_listing(parties["seller"])
    PropertyOwnership.objects.filter(property=listing_obj.property).update(status="PENDING")
    req = _offer(listing_obj, parties["buyer"])
    with pytest.raises(PermissionDeniedError):
        services.accept_deal_request(request_id=req.pk, seller=parties["seller"])
    assert not Deal.objects.filter(listing=listing_obj).exists()


def test_expired_request_cannot_be_accepted(listing, parties):
    req = _offer(listing, parties["buyer"])
    DealRequest.objects.filter(pk=req.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
    with pytest.raises(InvalidTransitionError):
        services.accept_deal_request(request_id=req.pk, seller=parties["seller"])


@pytest.mark.django_db(transaction=True)
def test_concurrent_acceptance_creates_only_one_deal(make_listing, make_user):
    """Two buyers, two accept calls at the same moment. Exactly one deal may result."""
    seller = make_user(roles=(RoleCode.SELLER,))
    buyer_a = make_user(roles=(RoleCode.BUYER,))
    buyer_b = make_user(roles=(RoleCode.BUYER,))
    listing_obj = make_listing(seller)
    req_a = _offer(listing_obj, buyer_a)
    req_b = _offer(listing_obj, buyer_b)

    barrier = threading.Barrier(2)
    results = []

    def attempt(request_id):
        try:
            barrier.wait()
            services.accept_deal_request(request_id=request_id, seller=seller)
            results.append("ok")
        except Exception as exc:  # noqa: BLE001 - we count outcomes
            results.append(type(exc).__name__)
        finally:
            connections.close_all()

    threads = [threading.Thread(target=attempt, args=(r.pk,)) for r in (req_a, req_b)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert results.count("ok") == 1, results
    assert Deal.objects.filter(listing_id=listing_obj.pk).count() == 1
    listing_obj.refresh_from_db()
    assert listing_obj.status == ListingStatus.UNDER_DEAL


def test_db_constraint_blocks_second_active_deal_for_listing(listing, parties):
    from django.db import IntegrityError, transaction

    services.accept_deal_request(request_id=_offer(listing, parties["buyer"]).pk, seller=parties["seller"])
    with pytest.raises(IntegrityError), transaction.atomic():
        Deal.objects.create(listing=listing, buyer=parties["buyer2"], seller=parties["seller"])
