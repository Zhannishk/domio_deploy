from decimal import Decimal

import pytest

from apps.common.exceptions import ConflictError, PermissionDeniedError
from apps.deals import services as deal_services
from apps.deals.access import DealAccess, deal_access_for
from apps.professionals import services
from apps.professionals.models import (
    AssignmentStatus,
    ProfessionalCategory,
    ProfessionalProfile,
    ProfessionalQualificationDocument,
    ProfessionalStatus,
)
from apps.roles.models import RoleCode
from apps.roles.services import user_has_role

pytestmark = pytest.mark.django_db


@pytest.fixture
def parties(make_user):
    return {
        "seller": make_user(roles=(RoleCode.SELLER,)),
        "buyer": make_user(roles=(RoleCode.BUYER,)),
        "admin": make_user(roles=(RoleCode.ADMIN,)),
        "lawyer_user": make_user(roles=(RoleCode.BUYER,)),
    }


@pytest.fixture
def deal(make_listing, parties):
    listing = make_listing(parties["seller"], price="30000000.00")
    req = deal_services.create_deal_request(listing_id=listing.pk, buyer=parties["buyer"],
                                            proposed_price=Decimal("30000000.00"))
    return deal_services.accept_deal_request(request_id=req.pk, seller=parties["seller"])


@pytest.fixture
def verified_lawyer(parties, make_user):
    profile = ProfessionalProfile.objects.create(
        user=parties["lawyer_user"], category=ProfessionalCategory.LAWYER, display_name="Тимур Касымов",
    )
    # Verification requires qualification evidence (business rule in services.review_profile).
    ProfessionalQualificationDocument.objects.create(
        profile=profile, storage_key=f"test/qualification/{profile.pk}.pdf", original_filename="licence.pdf",
        content_type="application/pdf", size_bytes=1024, sha256="0" * 64,
    )
    services.review_profile(profile=profile, admin=parties["admin"], status=ProfessionalStatus.VERIFIED)
    profile.refresh_from_db()
    return profile


def test_professional_profile_starts_pending_and_is_not_invitable(parties, deal):
    profile = ProfessionalProfile.objects.create(
        user=parties["lawyer_user"], category=ProfessionalCategory.LAWYER, display_name="Не проверен",
    )
    with pytest.raises(ConflictError) as exc:
        services.invite_professional(deal=deal, actor=parties["buyer"], professional=profile)
    assert exc.value.code == "professional_not_verified"


def test_admin_verification_grants_professional_role(parties, verified_lawyer):
    assert verified_lawyer.status == ProfessionalStatus.VERIFIED
    assert user_has_role(parties["lawyer_user"], RoleCode.LAWYER)


def test_non_admin_cannot_verify(parties, make_user):
    profile = ProfessionalProfile.objects.create(
        user=make_user(), category=ProfessionalCategory.NOTARY, display_name="Нотариус",
    )
    with pytest.raises(PermissionDeniedError):
        services.review_profile(profile=profile, admin=parties["buyer"], status=ProfessionalStatus.VERIFIED)


def test_full_invitation_flow_requires_both_party_approval(parties, deal, verified_lawyer):
    invitation = services.invite_professional(deal=deal, actor=parties["buyer"], professional=verified_lawyer)
    services.respond_to_invitation(invitation=invitation, professional_user=parties["lawyer_user"], accept=True)
    assignment = deal.professional_assignments.get()
    assert assignment.status == AssignmentStatus.PENDING_APPROVAL

    # Before both parties approve, the professional has NO access.
    assert deal_access_for(user=parties["lawyer_user"], deal=deal) is None

    services.approve_assignment(assignment=assignment, user=parties["buyer"])
    assignment.refresh_from_db()
    assert assignment.status == AssignmentStatus.PENDING_APPROVAL
    assert deal_access_for(user=parties["lawyer_user"], deal=deal) is None

    services.approve_assignment(assignment=assignment, user=parties["seller"])
    assignment.refresh_from_db()
    assert assignment.status == AssignmentStatus.ACTIVE
    assert deal_access_for(user=parties["lawyer_user"], deal=deal) == DealAccess.PROFESSIONAL


def test_only_invited_professional_can_accept(parties, deal, verified_lawyer, make_user):
    invitation = services.invite_professional(deal=deal, actor=parties["buyer"], professional=verified_lawyer)
    with pytest.raises(PermissionDeniedError):
        services.respond_to_invitation(invitation=invitation, professional_user=make_user(), accept=True)


def test_revocation_removes_access_but_keeps_history(parties, deal, verified_lawyer):
    from apps.professionals.models import ProfessionalAssignment

    invitation = services.invite_professional(deal=deal, actor=parties["buyer"], professional=verified_lawyer)
    services.respond_to_invitation(invitation=invitation, professional_user=parties["lawyer_user"], accept=True)
    assignment = deal.professional_assignments.get()
    services.approve_assignment(assignment=assignment, user=parties["buyer"])
    services.approve_assignment(assignment=assignment, user=parties["seller"])
    assert deal_access_for(user=parties["lawyer_user"], deal=deal) == DealAccess.PROFESSIONAL

    services.revoke_assignment(assignment=assignment, user=parties["seller"])
    assert deal_access_for(user=parties["lawyer_user"], deal=deal) is None
    assert ProfessionalAssignment.objects.filter(pk=assignment.pk, status=AssignmentStatus.REVOKED).exists()


def test_reinvitation_allowed_after_revocation(parties, deal, verified_lawyer):
    invitation = services.invite_professional(deal=deal, actor=parties["buyer"], professional=verified_lawyer)
    services.respond_to_invitation(invitation=invitation, professional_user=parties["lawyer_user"], accept=True)
    assignment = deal.professional_assignments.get()
    services.revoke_assignment(assignment=assignment, user=parties["buyer"])
    again = services.invite_professional(deal=deal, actor=parties["seller"], professional=verified_lawyer)
    assert again.pk != invitation.pk


def test_suspension_revokes_active_assignments(parties, deal, verified_lawyer):
    invitation = services.invite_professional(deal=deal, actor=parties["buyer"], professional=verified_lawyer)
    services.respond_to_invitation(invitation=invitation, professional_user=parties["lawyer_user"], accept=True)
    assignment = deal.professional_assignments.get()
    services.approve_assignment(assignment=assignment, user=parties["buyer"])
    services.approve_assignment(assignment=assignment, user=parties["seller"])

    services.review_profile(profile=verified_lawyer, admin=parties["admin"], status=ProfessionalStatus.SUSPENDED,
                            reason="Нарушение")
    assignment.refresh_from_db()
    assert assignment.status == AssignmentStatus.REVOKED
    assert not user_has_role(parties["lawyer_user"], RoleCode.LAWYER)


def test_outsider_cannot_invite(parties, deal, verified_lawyer, make_user):
    with pytest.raises(PermissionDeniedError):
        services.invite_professional(deal=deal, actor=make_user(), professional=verified_lawyer)
