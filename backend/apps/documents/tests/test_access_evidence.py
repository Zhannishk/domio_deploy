"""C1 evidence (risk R1): an outsider asks the real HTTP API for another deal's document.

Run: pytest -v apps/documents/tests/test_access_evidence.py apps/professionals/tests/test_revocation_evidence.py
"""
import pytest

from apps.documents import services
from apps.documents.models import DocumentCategory
from apps.documents.tests.test_documents import _upload, deal, parties  # noqa: F401  (fixtures)

pytestmark = pytest.mark.django_db


def test_c1_participant_reads_own_deal_document_over_http(deal, parties, as_user):
    version = services.upload_deal_document(deal=deal, user=parties["seller"],
                                            category=DocumentCategory.SELLER_DOCUMENT,
                                            title="Title deed", upload=_upload())
    response = as_user(parties["buyer"]).get(f"/api/v1/documents/{version.document_id}/")
    assert response.status_code == 200


def test_c1_outsider_gets_404_for_another_deals_document_over_http(deal, parties, as_user):
    version = services.upload_deal_document(deal=deal, user=parties["seller"],
                                            category=DocumentCategory.SELLER_DOCUMENT,
                                            title="Title deed", upload=_upload())
    response = as_user(parties["outsider"]).get(f"/api/v1/documents/{version.document_id}/")
    assert response.status_code == 404          # the document's existence is not revealed
    assert "Title deed" not in response.content.decode()


def test_c1_outsider_listing_another_deals_documents_is_refused(deal, parties, as_user):
    services.upload_deal_document(deal=deal, user=parties["seller"],
                                  category=DocumentCategory.SELLER_DOCUMENT,
                                  title="Title deed", upload=_upload())
    response = as_user(parties["outsider"]).get(f"/api/v1/deals/{deal.pk}/documents/")
    assert response.status_code in (403, 404)
    assert "Title deed" not in response.content.decode()
