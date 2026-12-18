from datetime import date
from decimal import Decimal

import pytest

from apps.common.exceptions import InvalidTransitionError, PermissionDeniedError
from apps.deals import services
from apps.deals.models import DealStatus, DealTask, TaskStatus, TermsStatus
from apps.listings.models import ListingStatus
from apps.roles.models import RoleCode

pytestmark = pytest.mark.django_db


@pytest.fixture
def parties(make_user):
    return {
        "seller": make_user(roles=(RoleCode.SELLER,)),
        "buyer": make_user(roles=(RoleCode.BUYER,)),
        "admin": make_user(roles=(RoleCode.ADMIN,)),
        "outsider": make_user(roles=(RoleCode.BUYER,)),
    }


@pytest.fixture
def deal(make_listing, parties):
    listing = make_listing(parties["seller"], price="50000000.00")
    req = services.create_deal_request(listing_id=listing.pk, buyer=parties["buyer"],
                                       proposed_price=Decimal("50000000.00"))
    deal = services.accept_deal_request(request_id=req.pk, seller=parties["seller"])
    # Acceptance creates no terms; the buyer proposes the first version, as in the product flow.
    services.propose_terms(deal=deal, user=parties["buyer"], fields=_terms_fields())
    deal.refresh_from_db()
    return deal


def _terms_fields(price="50000000.00", method="CASH", **extra):
    base = dict(price=Decimal(price), currency="KZT", payment_method=method, payment_conditions="",
                deposit_conditions="", mortgage_details="", handover_date=None, vacating_date=None,
                included_items="", additional_conditions="")
    base.update(extra)
    return base


# ------------------------------------------------------------------ terms versioning & approvals

def test_new_version_never_overwrites_old_one(deal, parties):
    v1 = deal.terms_versions.get(version_number=1)
    services.propose_terms(deal=deal, user=parties["buyer"], fields=_terms_fields(price="49000000.00"))
    v1.refresh_from_db()
    assert v1.price == Decimal("50000000.00")
    assert v1.status == TermsStatus.SUPERSEDED
    assert deal.terms_versions.count() == 2


def test_both_parties_must_approve_same_version(deal, parties):
    v1 = deal.terms_versions.get(version_number=1)
    services.approve_terms(terms=v1, user=parties["buyer"], approved=True)
    v1.refresh_from_db()
    assert v1.status == TermsStatus.PENDING
    services.approve_terms(terms=v1, user=parties["seller"], approved=True)
    v1.refresh_from_db()
    deal.refresh_from_db()
    assert v1.status == TermsStatus.ACCEPTED
    assert deal.current_terms_id == v1.pk


def test_approvals_do_not_carry_over_to_new_version(deal, parties):
    v1 = deal.terms_versions.get(version_number=1)
    services.approve_terms(terms=v1, user=parties["buyer"], approved=True)
    v2 = services.propose_terms(deal=deal, user=parties["seller"], fields=_terms_fields(price="49500000.00"))
    # Buyer approved v1 only. Seller's counter-proposal must be approved by both afresh.
    services.approve_terms(terms=v2, user=parties["seller"], approved=True)
    v2.refresh_from_db()
    assert v2.status == TermsStatus.PENDING
    assert v2.approvals.count() == 1


def test_outsider_cannot_propose_or_approve_terms(deal, parties):
    v1 = deal.terms_versions.get(version_number=1)
    with pytest.raises(PermissionDeniedError):
        services.propose_terms(deal=deal, user=parties["outsider"], fields=_terms_fields())
    with pytest.raises(PermissionDeniedError):
        services.approve_terms(terms=v1, user=parties["outsider"], approved=True)


def test_mortgage_terms_add_financing_tasks(deal, parties):
    services.propose_terms(deal=deal, user=parties["buyer"],
                           fields=_terms_fields(method="MORTGAGE", mortgage_details="Halyk, 15 лет"))
    titles = set(deal.tasks.values_list("title", flat=True))
    assert any("ипотеч" in t.lower() for t in titles)


# ------------------------------------------------------------------ status transitions

def test_cannot_move_to_document_preparation_without_accepted_terms(deal, parties):
    with pytest.raises(InvalidTransitionError) as exc:
        services.transition_deal(deal=deal, actor=parties["buyer"], target=DealStatus.DOCUMENT_PREPARATION)
    assert exc.value.code == "terms_not_accepted"


def test_deposit_must_be_confirmed_before_document_preparation(deal, parties):
    v1 = deal.terms_versions.get(version_number=1)
    services.approve_terms(terms=v1, user=parties["buyer"], approved=True)
    services.approve_terms(terms=v1, user=parties["seller"], approved=True)
    deal.refresh_from_db()
    with pytest.raises(InvalidTransitionError) as exc:
        services.transition_deal(deal=deal, actor=parties["seller"], target=DealStatus.DOCUMENT_PREPARATION)
    assert exc.value.code == "deposit_not_confirmed"


def test_valid_transition_chain_after_terms_accepted(deal, parties):
    deal = _drive_to_registration(deal, parties)
    assert deal.status == DealStatus.REGISTRATION


def test_cannot_skip_stages(deal, parties):
    with pytest.raises(InvalidTransitionError):
        services.transition_deal(deal=deal, actor=parties["buyer"], target=DealStatus.PAYMENT_PROCESS)


def test_completed_cannot_be_set_directly(deal, parties):
    with pytest.raises(InvalidTransitionError) as exc:
        services.transition_deal(deal=deal, actor=parties["admin"], target=DealStatus.COMPLETED)
    assert exc.value.code == "use_complete_endpoint"


def test_cancel_requires_reason_and_releases_listing(deal, parties):
    with pytest.raises(Exception):
        services.transition_deal(deal=deal, actor=parties["buyer"], target=DealStatus.CANCELLED, reason="")
    services.transition_deal(deal=deal, actor=parties["buyer"], target=DealStatus.CANCELLED, reason="Передумал")
    deal.refresh_from_db()
    deal.listing.refresh_from_db()
    assert deal.status == DealStatus.CANCELLED
    assert deal.listing.status == ListingStatus.ACTIVE


def test_dispute_suspends_and_only_admin_can_resume(deal, parties):
    deal = services.transition_deal(deal=deal, actor=parties["buyer"], target=DealStatus.DISPUTED,
                                    reason="Спорная площадь")
    assert deal.status == DealStatus.DISPUTED
    # Participants cannot move a disputed deal.
    with pytest.raises(InvalidTransitionError):
        services.transition_deal(deal=deal, actor=parties["seller"], target=DealStatus.CANCELLED, reason="x")
    with pytest.raises(PermissionDeniedError):
        services.resume_disputed_deal(deal=deal, admin=parties["buyer"])
    resumed = services.resume_disputed_deal(deal=deal, admin=parties["admin"])
    assert resumed.status == DealStatus.TERMS_AGREEMENT


def test_outsider_cannot_transition(deal, parties):
    with pytest.raises(PermissionDeniedError):
        services.transition_deal(deal=deal, actor=parties["outsider"], target=DealStatus.DOCUMENT_PREPARATION)


# ------------------------------------------------------------------ tasks and completion

def _pay(deal, kind, parties):
    """Buyer claims the open payment of this kind with a receipt in the deal; the seller confirms it."""
    from apps.deals.models import DealPayment, PaymentStatus
    from apps.documents.models import Document, DocumentCategory

    payment = DealPayment.objects.get(deal=deal, kind=kind, status=PaymentStatus.OBLIGATION)
    receipt = Document.objects.create(deal=deal, category=DocumentCategory.PAYMENT_RECEIPT,
                                      title=f"{kind} receipt", uploaded_by=parties["buyer"])
    services.claim_payment(deal=deal, payment_id=payment.pk, user=parties["buyer"], receipt_document=receipt)
    services.confirm_payment(deal=deal, payment_id=payment.pk, user=parties["seller"])
    deal.refresh_from_db()
    return deal


def _accept_terms_and_pay_deposit(deal, parties):
    from apps.deals.models import PaymentKind

    v1 = deal.terms_versions.get(version_number=1)
    services.approve_terms(terms=v1, user=parties["buyer"], approved=True)
    services.approve_terms(terms=v1, user=parties["seller"], approved=True)
    deal.refresh_from_db()
    return _pay(deal, PaymentKind.DEPOSIT, parties)


def _drive_to_registration(deal, parties):
    from apps.deals.models import PaymentKind

    deal = _accept_terms_and_pay_deposit(deal, parties)
    for target in (DealStatus.DOCUMENT_PREPARATION, DealStatus.PROFESSIONAL_REVIEW, DealStatus.PAYMENT_PROCESS):
        deal = services.transition_deal(deal=deal, actor=parties["seller"], target=target)
    deal = _pay(deal, PaymentKind.FULL_PAYMENT, parties)
    return services.transition_deal(deal=deal, actor=parties["seller"], target=DealStatus.REGISTRATION)


def _complete_all_tasks(deal, user):
    for task in deal.tasks.filter(status=TaskStatus.PENDING):
        if task.mandatory:
            services.complete_task(task=task, user=user)


def test_completion_blocked_until_mandatory_tasks_done(deal, parties):
    deal = _drive_to_registration(deal, parties)
    blockers = services.completion_blockers(deal)
    assert "mandatory_tasks_open" in blockers
    assert "buyer_confirmation_missing" in blockers


def test_completion_requires_both_confirmations(deal, parties):
    deal = _drive_to_registration(deal, parties)
    _complete_all_tasks(deal, parties["seller"])

    services.confirm_completion(deal=deal, user=parties["buyer"])
    deal.refresh_from_db()
    assert deal.status == DealStatus.REGISTRATION  # seller has not confirmed yet

    services.confirm_completion(deal=deal, user=parties["seller"])
    deal.refresh_from_db()
    deal.listing.refresh_from_db()
    assert deal.status == DealStatus.COMPLETED
    assert deal.listing.status == ListingStatus.SOLD


def test_completion_blocked_when_one_mandatory_task_open(deal, parties):
    deal = _drive_to_registration(deal, parties)
    tasks = list(deal.tasks.filter(mandatory=True))
    for task in tasks[:-1]:
        services.complete_task(task=task, user=parties["seller"])
    services.confirm_completion(deal=deal, user=parties["buyer"])
    services.confirm_completion(deal=deal, user=parties["seller"])
    deal.refresh_from_db()
    assert deal.status == DealStatus.REGISTRATION


def test_confirmation_only_allowed_in_registration(deal, parties):
    with pytest.raises(InvalidTransitionError):
        services.confirm_completion(deal=deal, user=parties["buyer"])


def test_task_cannot_be_completed_twice(deal, parties):
    task = deal.tasks.first()
    services.complete_task(task=task, user=parties["buyer"])
    with pytest.raises(Exception) as exc:
        services.complete_task(task=task, user=parties["buyer"])
    assert getattr(exc.value, "code", "") == "task_already_done"


def test_outsider_cannot_complete_tasks(deal, parties):
    task = deal.tasks.first()
    with pytest.raises(PermissionDeniedError):
        services.complete_task(task=task, user=parties["outsider"])


def test_activity_history_records_actions(deal, parties):
    from apps.deals.models import DealActivity

    services.complete_task(task=deal.tasks.first(), user=parties["buyer"])
    actions = set(DealActivity.objects.filter(deal=deal).values_list("action", flat=True))
    assert {"deal.created", "task.completed"} <= actions


def test_stage_progress_reports_incomplete_stages(deal, parties):
    progress = services.stage_progress(deal)
    assert progress["REGISTRATION"] is False
    assert set(progress.keys()) == {"TERMS_AGREEMENT", "DOCUMENT_COLLECTION", "PROPERTY_VERIFICATION",
                                    "PROFESSIONAL_REVIEW", "PAYMENT_PREPARATION", "REGISTRATION", "COMPLETION"}
