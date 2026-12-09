from django.http import FileResponse, Http404
from rest_framework import generics, serializers, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import DomainError, NotFoundError
from apps.deals.access import can_read_deal
from apps.deals.models import Deal
from apps.documents import services
from apps.documents.models import Document, DocumentCategory, DocumentVersion, ReviewStatus
from apps.documents.storage import get_storage
from apps.documents.storage.local import LocalPrivateStorage
from apps.documents.validation import validate_document_upload
from apps.properties.models import Property
from apps.roles.permissions import IsSellerLike


def _ip(request):
    return request.META.get("REMOTE_ADDR")


class DocumentVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentVersion
        fields = ["id", "version_number", "original_filename", "content_type", "size_bytes", "created_at"]
        read_only_fields = fields


class DocumentSerializer(serializers.ModelSerializer):
    latest_version = serializers.SerializerMethodField()
    versions = DocumentVersionSerializer(many=True, read_only=True)
    approvals = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = ["id", "category", "title", "review_status", "review_comment", "reviewed_at",
                  "uploaded_by", "latest_version", "versions", "approvals", "created_at"]
        read_only_fields = fields

    def get_approvals(self, obj):
        return services.approval_rows(obj)

    def get_latest_version(self, obj):
        latest = next(iter(obj.versions.all()), None)
        return DocumentVersionSerializer(latest).data if latest else None


class DocumentUploadSerializer(serializers.Serializer):
    category = serializers.ChoiceField(choices=DocumentCategory.choices)
    title = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class DocumentReviewSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=ReviewStatus.choices)
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


def _read_file(request):
    file = request.FILES.get("file")
    if file is None:
        raise DomainError("Прикрепите файл в поле 'file'.", code="file_required")
    return validate_document_upload(file.name, file.read())


class DealDocumentListUploadView(APIView):
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        deal = _deal_or_404(request, pk)
        docs = (Document.objects.filter(deal=deal)
                .prefetch_related("versions").select_related("uploaded_by").order_by("-created_at"))
        return Response(DocumentSerializer(docs, many=True).data)

    def post(self, request, pk):
        deal = _deal_or_404(request, pk)
        data = DocumentUploadSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        upload = _read_file(request)
        version = services.upload_deal_document(
            deal=deal, user=request.user, category=data.validated_data["category"],
            title=data.validated_data["title"] or upload.filename, upload=upload, ip=_ip(request),
        )
        return Response(DocumentVersionSerializer(version).data, status=status.HTTP_201_CREATED)


class PropertyDocumentUploadView(APIView):
    """Ownership or mandate evidence. Used before claiming ownership or representation."""

    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [IsSellerLike]

    def post(self, request, pk):
        try:
            prop = Property.objects.get(pk=pk)
        except Property.DoesNotExist as exc:
            raise NotFoundError("Объект не найден.", code="property_not_found") from exc
        upload = _read_file(request)
        document = Document.objects.create(
            property=prop,
            category=DocumentCategory.PROPERTY_DOCUMENT,
            title=request.data.get("title") or upload.filename,
            uploaded_by=request.user,
        )
        from apps.documents.services import _store_version
        from apps.audit import services as audit

        version = _store_version(document=document, user=request.user, upload=upload)
        audit.record(action="document.property_uploaded", entity_type="property", entity_id=prop.pk,
                     actor=request.user, metadata={"document_id": str(document.pk)}, ip=_ip(request))
        return Response({"document_id": str(document.pk), "version": DocumentVersionSerializer(version).data},
                        status=status.HTTP_201_CREATED)


class DocumentDetailView(generics.RetrieveAPIView):
    serializer_class = DocumentSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return services.get_document_for_user(document_id=self.kwargs["pk"], user=self.request.user)


class DocumentVersionUploadView(APIView):
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        document = services.get_document_for_user(document_id=pk, user=request.user)
        upload = _read_file(request)
        version = services.upload_new_version(document=document, user=request.user, upload=upload, ip=_ip(request))
        return Response(DocumentVersionSerializer(version).data, status=status.HTTP_201_CREATED)


class DocumentReviewView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        document = services.get_document_for_user(document_id=pk, user=request.user)
        data = DocumentReviewSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        document = services.review_document(document=document, reviewer=request.user,
                                            status=data.validated_data["status"],
                                            comment=data.validated_data["comment"], ip=_ip(request))
        return Response(DocumentSerializer(document).data)


class DocumentDownloadLinkView(APIView):
    """Issues a short-lived signed URL. The permanent storage key is never returned."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk, version_pk):
        document = services.get_document_for_user(document_id=pk, user=request.user)
        try:
            version = DocumentVersion.objects.get(pk=version_pk, document=document)
        except DocumentVersion.DoesNotExist as exc:
            raise NotFoundError("Версия документа не найдена.", code="version_not_found") from exc
        url = services.signed_download_url(document=document, version=version, user=request.user, ip=_ip(request))
        return Response({"url": url})


class SignedFileDownloadView(APIView):
    """Serves a private object for a valid, unexpired token. Used by local storage only.

    S3 deployments never reach this view; their signed URLs point at the bucket.
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        if not isinstance(get_storage(), LocalPrivateStorage):
            raise Http404
        token = request.query_params.get("token", "")
        payload = LocalPrivateStorage.resolve_token(token)
        try:
            data = get_storage().get(payload["k"])
        except FileNotFoundError as exc:
            raise Http404 from exc
        from io import BytesIO

        response = FileResponse(BytesIO(data), as_attachment=True, filename=payload["f"])
        response["Cache-Control"] = "private, no-store"
        return response


def _deal_or_404(request, pk) -> Deal:
    try:
        deal = Deal.objects.get(pk=pk)
    except Deal.DoesNotExist as exc:
        raise NotFoundError("Сделка не найдена.", code="deal_not_found") from exc
    if not can_read_deal(user=request.user, deal=deal):
        raise NotFoundError("Сделка не найдена.", code="deal_not_found")
    return deal
