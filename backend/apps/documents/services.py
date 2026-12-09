import uuid

from django.conf import settings
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.audit import services as audit
from apps.common.exceptions import DomainError, NotFoundError, PermissionDeniedError
from apps.deals.access import DealAccess, deal_access_for
from apps.documents.models import (
    Document,
    DocumentApproval,
    DocumentApprovalDecision,
    DocumentCategory,
    DocumentVersion,
    ReviewStatus,
)
from apps.documents.storage import get_storage
from apps.documents.validation import ValidatedUpload

# Which deal roles may upload each category.
_UPLOAD_RULES = {
    DocumentCategory.SELLER_DOCUMENT: {DealAccess.SELLER},
    DocumentCategory.BUYER_DOCUMENT: {DealAccess.BUYER},
    DocumentCategory.PROPERTY_DOCUMENT: {DealAccess.BUYER, DealAccess.SELLER},
    DocumentCategory.AGREEMENT: {DealAccess.BUYER, DealAccess.SELLER},
    DocumentCategory.PROFESSIONAL_DOCUMENT: {DealAccess.PROFESSIONAL},
    DocumentCategory.FINAL_DOCUMENT: {DealAccess.BUYER, DealAccess.SELLER},
    DocumentCategory.PAYMENT_RECEIPT: {DealAccess.BUYER, DealAccess.SELLER},
}


def _new_storage_key(scope: str) -> str:
    return f"{scope}/{uuid.uuid4().hex[:2]}/{uuid.uuid4()}"


def _ensure_deal_upload(*, deal, user, category):
    access = deal_access_for(user=user, deal=deal)
    if access is None:
        raise PermissionDeniedError("У вас нет доступа к этой сделке.")
    if access not in _UPLOAD_RULES[category]:
        raise PermissionDeniedError("Ваша роль не позволяет загрузить документ этой категории.")


@transaction.atomic
def upload_deal_document(*, deal, user, category: str, title: str, upload: ValidatedUpload, ip=None) -> DocumentVersion:
    # Receipts stay allowed after closing: fees and deposit returns are paid after the deal ends.
    if deal.status in {"CANCELLED", "COMPLETED"} and category != DocumentCategory.PAYMENT_RECEIPT:
        raise DomainError("Документы нельзя загружать в завершённую или отменённую сделку.", code="deal_closed")
    _ensure_deal_upload(deal=deal, user=user, category=category)

    document = Document.objects.create(deal=deal, category=category, title=title[:200] or upload.filename, uploaded_by=user)
    version = _store_version(document=document, user=user, upload=upload)
    audit.record(action="document.uploaded", entity_type="deal", entity_id=deal.pk, actor=user,
                 metadata={"document_id": str(document.pk), "category": category}, ip=ip)
    return version


@transaction.atomic
def upload_new_version(*, document: Document, user, upload: ValidatedUpload, ip=None) -> DocumentVersion:
    """Add a new version. The previous version stays downloadable. Review resets to PENDING."""
    if document.deal_id:
        access = deal_access_for(user=user, deal=document.deal)
        if access is None or access not in _UPLOAD_RULES[document.category]:
            raise PermissionDeniedError("Вы не можете загрузить новую версию этого документа.")
    elif document.uploaded_by_id != user.pk:
        raise PermissionDeniedError("Только автор может загрузить новую версию.")

    document = Document.objects.select_for_update().get(pk=document.pk)
    version = _store_version(document=document, user=user, upload=upload)
    document.review_status = ReviewStatus.PENDING
    document.reviewed_by = None
    document.reviewed_at = None
    document.save(update_fields=["review_status", "reviewed_by", "reviewed_at", "updated_at"])
    audit.record(action="document.version_uploaded", entity_type="document", entity_id=document.pk, actor=user,
                 metadata={"version": version.version_number}, ip=ip)
    return version


def _store_version(*, document: Document, user, upload: ValidatedUpload) -> DocumentVersion:
    scope = f"deal-{document.deal_id}" if document.deal_id else f"property-{document.property_id}"
    key = _new_storage_key(scope)
    get_storage().put(key, upload.data, upload.content_type)
    next_number = (document.versions.aggregate(m=Max("version_number"))["m"] or 0) + 1
    return DocumentVersion.objects.create(
        document=document,
        version_number=next_number,
        storage_key=key,
        original_filename=upload.filename,
        content_type=upload.content_type,
        size_bytes=len(upload.data),
        sha256=upload.sha256,
        uploaded_by=user,
    )


def user_can_read_document(*, document: Document, user) -> bool:
    if user.is_admin_user:
        return True
    if document.deal_id:
        return deal_access_for(user=user, deal=document.deal) is not None
    # Property documents: uploader and admins only.
    return document.uploaded_by_id == user.pk


def signed_download_url(*, document: Document, version: DocumentVersion, user, ip=None) -> str:
    if not user_can_read_document(document=document, user=user):
        raise PermissionDeniedError("У вас нет доступа к этому документу.")
    ttl = settings.SIGNED_URL_TTL_SECONDS
    url = get_storage().signed_url(version.storage_key, version.original_filename, ttl)
    audit.record(action="document.download_link_issued", entity_type="document", entity_id=document.pk,
                 actor=user, metadata={"version": version.version_number}, ip=ip)
    return url


@transaction.atomic
def review_document(*, document: Document, reviewer, status: str, comment: str = "", ip=None) -> Document:
    if status not in ReviewStatus.values:
        raise DomainError("Недопустимый статус проверки.", code="invalid_review_status")
    if document.uploaded_by_id == reviewer.pk and not reviewer.is_admin_user:
        raise PermissionDeniedError("Нельзя проверять собственный документ.")

    if document.deal_id:
        access = deal_access_for(user=reviewer, deal=document.deal)
        if not (reviewer.is_admin_user or access in {DealAccess.BUYER, DealAccess.SELLER, DealAccess.PROFESSIONAL}):
            raise PermissionDeniedError("У вас нет права проверять документы этой сделки.")
    elif not reviewer.is_admin_user:
        raise PermissionDeniedError("Документы объекта проверяет администратор.")

    if document.deal_id and not reviewer.is_admin_user:
        return _record_participant_decision(document=document, reviewer=reviewer, decision=status,
                                            comment=comment, ip=ip)

    document.review_status = status
    document.reviewed_by = reviewer
    document.reviewed_at = timezone.now()
    document.review_comment = comment[:500]
    document.save(update_fields=["review_status", "reviewed_by", "reviewed_at", "review_comment", "updated_at"])
    audit.record(action="document.reviewed", entity_type="document", entity_id=document.pk, actor=reviewer,
                 metadata={"status": status}, ip=ip)
    return document


def required_approvers(document: Document) -> list[tuple]:
    """Deal parties and active professionals who must approve a deal document, minus its uploader."""
    from apps.professionals.models import AssignmentStatus, ProfessionalAssignment

    deal = document.deal
    candidates = [(deal.buyer, DealAccess.BUYER), (deal.seller, DealAccess.SELLER)]
    assignments = ProfessionalAssignment.objects.select_related("professional__user").filter(
        deal=deal, status=AssignmentStatus.ACTIVE)
    candidates += [(a.professional.user, DealAccess.PROFESSIONAL) for a in assignments]

    seen, result = set(), []
    for user, role in candidates:
        if user.pk == document.uploaded_by_id or user.pk in seen:
            continue
        seen.add(user.pk)
        result.append((user, role))
    return result


def latest_version(document: Document) -> DocumentVersion | None:
    return document.versions.order_by("-version_number").first()


def approval_rows(document: Document) -> list[dict]:
    """Per-participant board for the deal room: every required approver, then any other decision."""
    if not document.deal_id:
        return []
    version = latest_version(document)
    decisions = {}
    if version is not None:
        decisions = {a.user_id: a for a in DocumentApproval.objects.select_related("user").filter(version=version)}

    rows, required_ids = [], set()
    for user, role in required_approvers(document):
        required_ids.add(user.pk)
        rows.append(_approval_row(user, role, decisions.get(user.pk), required=True))
    for user_id, approval in decisions.items():
        if user_id not in required_ids:
            rows.append(_approval_row(approval.user, "OTHER", approval, required=False))
    return rows


def _approval_row(user, role, approval, *, required: bool) -> dict:
    return {
        "user_id": str(user.pk),
        "full_name": user.full_name,
        "role": role,
        "required": required,
        "decision": approval.decision if approval else None,
        "comment": approval.comment if approval else "",
        "decided_at": approval.updated_at if approval else None,
    }


def _calculate_review_status(document: Document, version: DocumentVersion) -> str:
    decisions = {a.user_id: a.decision for a in DocumentApproval.objects.filter(version=version)}
    if DocumentApprovalDecision.NEEDS_CHANGES in decisions.values():
        return ReviewStatus.NEEDS_CHANGES
    approved = {user_id for user_id, decision in decisions.items() if decision == DocumentApprovalDecision.APPROVED}
    required_ids = {user.pk for user, _ in required_approvers(document)}
    if approved and required_ids <= approved:
        return ReviewStatus.APPROVED
    return ReviewStatus.PENDING


def _record_participant_decision(*, document: Document, reviewer, decision: str, comment: str, ip) -> Document:
    if decision not in DocumentApprovalDecision.values:
        raise DomainError("Выберите одобрение или запрос изменений.", code="invalid_review_status")
    version = latest_version(document)
    if version is None:
        raise DomainError("У документа нет версий для согласования.", code="no_document_version")

    DocumentApproval.objects.update_or_create(
        version=version, user=reviewer,
        defaults={"decision": decision, "comment": comment[:500]},
    )
    document = Document.objects.select_for_update().get(pk=document.pk)
    document.review_status = _calculate_review_status(document, version)
    document.reviewed_by = reviewer
    document.reviewed_at = timezone.now()
    document.review_comment = comment[:500]
    document.save(update_fields=["review_status", "reviewed_by", "reviewed_at", "review_comment", "updated_at"])
    audit.record(action="document.approval_recorded", entity_type="document", entity_id=document.pk,
                 actor=reviewer, metadata={"decision": decision, "version": version.version_number,
                                           "status": document.review_status}, ip=ip)
    return document


def get_document_for_user(*, document_id, user) -> Document:
    try:
        document = Document.objects.select_related("deal").get(pk=document_id)
    except Document.DoesNotExist as exc:
        raise NotFoundError("Документ не найден.", code="document_not_found") from exc
    if not user_can_read_document(document=document, user=user):
        # Return 404 rather than 403 so existence of other deals' documents is not revealed.
        raise NotFoundError("Документ не найден.", code="document_not_found")
    return document
