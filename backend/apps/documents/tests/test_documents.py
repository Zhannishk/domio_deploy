from decimal import Decimal

import pytest

from apps.common.exceptions import DomainError, NotFoundError, PermissionDeniedError
from apps.deals import services as deal_services
from apps.documents import services
from apps.documents.models import DocumentCategory, ReviewStatus
from apps.documents.validation import validate_document_upload
from apps.roles.models import RoleCode

pytestmark = pytest.mark.django_db

PDF_BYTES = b"%PDF-1.4 test content"


@pytest.fixture
def parties(make_user):
    return {
        "seller": make_user(roles=(RoleCode.SELLER,)),
        "buyer": make_user(roles=(RoleCode.BUYER,)),
        "outsider": make_user(roles=(RoleCode.BUYER,)),
    }


@pytest.fixture
def deal(make_listing, parties):
    listing = make_listing(parties["seller"], price="30000000.00")
    req = deal_services.create_deal_request(listing_id=listing.pk, buyer=parties["buyer"],
                                            proposed_price=Decimal("30000000.00"))
    return deal_services.accept_deal_request(request_id=req.pk, seller=parties["seller"])


def _upload(name="contract.pdf", data=PDF_BYTES):
    return validate_document_upload(name, data)


def test_validation_rejects_wrong_signature():
    with pytest.raises(DomainError) as exc:
        validate_document_upload("fake.pdf", b"MZ\x90\x00 not a pdf")
    assert exc.value.code == "file_signature_mismatch"


def test_validation_rejects_disallowed_extension():
    with pytest.raises(DomainError) as exc:
        validate_document_upload("script.exe", b"MZ")
    assert exc.value.code == "file_type_not_allowed"


def test_validation_rejects_oversized_file():
    from django.conf import settings

    big = b"%PDF-" + b"0" * (settings.UPLOAD_MAX_BYTES + 1)
    with pytest.raises(DomainError) as exc:
        validate_document_upload("big.pdf", big)
    assert exc.value.code == "file_too_large"


def test_participant_uploads_and_downloads_via_signed_link(deal, parties):
    version = services.upload_deal_document(deal=deal, user=parties["seller"],
                                            category=DocumentCategory.SELLER_DOCUMENT,
                                            title="Свидетельство", upload=_upload())
    assert version.version_number == 1
    assert "/" in version.storage_key and not version.storage_key.startswith("/")

    document = version.document
    url = services.signed_download_url(document=document, version=version, user=parties["buyer"])
    assert "token=" in url
    assert version.storage_key not in url  # the permanent key is never exposed


def test_outsider_cannot_read_or_download(deal, parties):
    version = services.upload_deal_document(deal=deal, user=parties["seller"],
                                            category=DocumentCategory.SELLER_DOCUMENT,
                                            title="Док", upload=_upload())
    with pytest.raises(NotFoundError):
        services.get_document_for_user(document_id=version.document_id, user=parties["outsider"])
    with pytest.raises(PermissionDeniedError):
        services.signed_download_url(document=version.document, version=version, user=parties["outsider"])


def test_buyer_cannot_upload_seller_category(deal, parties):
    with pytest.raises(PermissionDeniedError):
        services.upload_deal_document(deal=deal, user=parties["buyer"], category=DocumentCategory.SELLER_DOCUMENT,
                                      title="Не моё", upload=_upload())


def test_new_version_keeps_previous_and_resets_review(deal, parties):
    v1 = services.upload_deal_document(deal=deal, user=parties["buyer"], category=DocumentCategory.BUYER_DOCUMENT,
                                       title="Паспорт", upload=_upload("passport.pdf"))
    services.review_document(document=v1.document, reviewer=parties["seller"], status=ReviewStatus.APPROVED)
    v2 = services.upload_new_version(document=v1.document, user=parties["buyer"], upload=_upload("passport2.pdf"))

    assert v2.version_number == 2
    assert v1.document.versions.count() == 2
    v1.document.refresh_from_db()
    assert v1.document.review_status == ReviewStatus.PENDING
    # The old version still exists in storage and in the database.
    assert v1.document.versions.filter(version_number=1).exists()


def test_uploader_cannot_review_own_document(deal, parties):
    version = services.upload_deal_document(deal=deal, user=parties["buyer"], category=DocumentCategory.BUYER_DOCUMENT,
                                            title="Своё", upload=_upload())
    with pytest.raises(PermissionDeniedError):
        services.review_document(document=version.document, reviewer=parties["buyer"], status=ReviewStatus.APPROVED)


def test_counterparty_can_review(deal, parties):
    version = services.upload_deal_document(deal=deal, user=parties["buyer"], category=DocumentCategory.BUYER_DOCUMENT,
                                            title="Паспорт", upload=_upload())
    doc = services.review_document(document=version.document, reviewer=parties["seller"], status=ReviewStatus.APPROVED)
    assert doc.review_status == ReviewStatus.APPROVED


def test_no_uploads_after_deal_closed(deal, parties):
    from apps.deals.models import DealStatus

    deal.status = DealStatus.CANCELLED
    deal.save()
    with pytest.raises(DomainError) as exc:
        services.upload_deal_document(deal=deal, user=parties["buyer"], category=DocumentCategory.BUYER_DOCUMENT,
                                      title="Поздно", upload=_upload())
    assert exc.value.code == "deal_closed"
