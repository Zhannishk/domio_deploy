"""C2 evidence (risk R2): a lawyer removed from a deal loses access to its documents over HTTP."""
import pytest

from apps.documents import services as document_services
from apps.documents.models import DocumentCategory
from apps.documents.validation import validate_document_upload
from apps.professionals import services
from apps.professionals.tests.test_professionals import deal, parties, verified_lawyer  # noqa: F401

pytestmark = pytest.mark.django_db


def test_c2_removed_lawyer_loses_document_access_over_http(parties, deal, verified_lawyer, as_user):
    version = document_services.upload_deal_document(
        deal=deal, user=parties["seller"], category=DocumentCategory.SELLER_DOCUMENT,
        title="Title deed", upload=validate_document_upload("deed.pdf", b"%PDF-1.4 test"))
    invitation = services.invite_professional(deal=deal, actor=parties["buyer"], professional=verified_lawyer)
    services.respond_to_invitation(invitation=invitation, professional_user=parties["lawyer_user"], accept=True)
    assignment = deal.professional_assignments.get()
    services.approve_assignment(assignment=assignment, user=parties["buyer"])
    services.approve_assignment(assignment=assignment, user=parties["seller"])
    lawyer = as_user(parties["lawyer_user"])
    before = lawyer.get(f"/api/v1/documents/{version.document_id}/")

    services.revoke_assignment(assignment=assignment, user=parties["seller"])
    after = lawyer.get(f"/api/v1/documents/{version.document_id}/")

    assert before.status_code == 200
    assert after.status_code == 404
