from rest_framework import generics, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import DomainError, NotFoundError
from apps.deals.models import Deal
from apps.deals.access import can_read_deal
from apps.professionals import services
from apps.professionals.models import (
    ProfessionalAssignment,
    ProfessionalInvitation,
    ProfessionalProfile,
    ProfessionalStatus,
)
from apps.professionals.serializers import (
    AdminProfessionalApplicationSerializer,
    AssignmentSerializer,
    InvitationCreateSerializer,
    InvitationSerializer,
    ProfessionalPublicSerializer,
    ProfessionalReviewSerializer,
    ProfessionalWriteSerializer,
)
from apps.roles.permissions import IsAdmin, IsProfessional


def _ip(request):
    return request.META.get("REMOTE_ADDR")


class ProfessionalCatalogView(generics.ListAPIView):
    """Public marketplace: verified professionals only."""

    serializer_class = ProfessionalPublicSerializer
    permission_classes = [AllowAny]
    pagination_class = None

    def get_queryset(self):
        qs = ProfessionalProfile.objects.filter(status=ProfessionalStatus.VERIFIED)
        return services.search_professionals(qs, self.request.query_params)


class ProfessionalDetailView(generics.RetrieveAPIView):
    serializer_class = ProfessionalPublicSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return ProfessionalProfile.objects.filter(status=ProfessionalStatus.VERIFIED)


class MyProfessionalProfileView(APIView):
    """Own profile: read, create, update. Verification status is shown but never set here."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = ProfessionalProfile.objects.filter(user=request.user).first()
        if profile is None:
            return Response({"detail": None}, status=status.HTTP_200_OK)
        return Response(_own_profile_data(profile))

    def put(self, request):
        serializer = ProfessionalWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = services.save_profile(user=request.user, data=dict(serializer.validated_data), ip=_ip(request))
        return Response(_own_profile_data(profile))


def _own_profile_data(profile):
    from apps.professionals.serializers import QualificationDocumentSerializer

    return {
        **ProfessionalPublicSerializer(profile).data,
        "status_reason": profile.status_reason,
        "qualification_documents": QualificationDocumentSerializer(
            profile.qualification_documents.order_by("created_at"), many=True
        ).data,
    }


class QualificationDocumentUploadView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        from apps.documents.validation import validate_document_upload

        file = request.FILES.get("file")
        if file is None:
            raise DomainError("Прикрепите файл в поле 'file'.", code="file_required")
        upload = validate_document_upload(file.name, file.read())
        doc = services.add_qualification_document(user=request.user, upload=upload, ip=_ip(request))
        return Response({"id": str(doc.pk), "filename": doc.original_filename}, status=status.HTTP_201_CREATED)


class InvitationCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        deal = _deal_or_404(request, pk)
        data = InvitationCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        profile = ProfessionalProfile.objects.filter(pk=data.validated_data["professional_id"]).first()
        if profile is None:
            raise NotFoundError("Специалист не найден.", code="professional_not_found")
        invitation = services.invite_professional(deal=deal, actor=request.user, professional=profile,
                                                  message=data.validated_data["message"], ip=_ip(request))
        return Response(InvitationSerializer(invitation).data, status=status.HTTP_201_CREATED)


class DealInvitationsView(generics.ListAPIView):
    serializer_class = InvitationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        deal = _deal_or_404(self.request, self.kwargs["pk"])
        return ProfessionalInvitation.objects.filter(deal=deal).select_related("professional")


class MyInvitationsView(generics.ListAPIView):
    serializer_class = InvitationSerializer
    permission_classes = [IsProfessional]

    def get_queryset(self):
        return ProfessionalInvitation.objects.filter(professional__user=self.request.user).select_related("professional")


class InvitationRespondView(APIView):
    permission_classes = [IsProfessional]

    def post(self, request, pk):
        accept = bool(request.data.get("accept"))
        try:
            invitation = ProfessionalInvitation.objects.get(pk=pk)
        except ProfessionalInvitation.DoesNotExist as exc:
            raise NotFoundError("Приглашение не найдено.", code="invitation_not_found") from exc
        invitation = services.respond_to_invitation(invitation=invitation, professional_user=request.user,
                                                    accept=accept, ip=_ip(request))
        return Response(InvitationSerializer(invitation).data)


class AssignmentApproveView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        assignment = _assignment_or_404(request, pk)
        assignment = services.approve_assignment(assignment=assignment, user=request.user, ip=_ip(request))
        return Response(AssignmentSerializer(assignment).data)


class AssignmentRevokeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        assignment = _assignment_or_404(request, pk)
        assignment = services.revoke_assignment(assignment=assignment, user=request.user, ip=_ip(request))
        return Response(AssignmentSerializer(assignment).data)


class DealAssignmentsView(generics.ListAPIView):
    serializer_class = AssignmentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        deal = _deal_or_404(self.request, self.kwargs["pk"])
        return ProfessionalAssignment.objects.filter(deal=deal).select_related("professional")


class MyAssignmentsView(generics.ListAPIView):
    """Professional: deals I am assigned to."""

    serializer_class = AssignmentSerializer
    permission_classes = [IsProfessional]

    def get_queryset(self):
        return ProfessionalAssignment.objects.filter(professional__user=self.request.user).select_related("professional")


# ---------------------------------------------------------------- admin


class AdminProfessionalQueueView(generics.ListAPIView):
    serializer_class = AdminProfessionalApplicationSerializer
    permission_classes = [IsAdmin]

    def get_queryset(self):
        return (
            ProfessionalProfile.objects.filter(status=ProfessionalStatus.PENDING)
            .select_related("user")
            .prefetch_related("qualification_documents")
            .order_by("created_at")
        )


class AdminQualificationDownloadView(APIView):
    """Short-lived link to one qualification document. Administrators only."""

    permission_classes = [IsAdmin]

    def post(self, request, pk):
        from django.conf import settings

        from apps.documents.storage import get_storage
        from apps.professionals.models import ProfessionalQualificationDocument
        from apps.audit import services as audit

        try:
            doc = ProfessionalQualificationDocument.objects.get(pk=pk)
        except ProfessionalQualificationDocument.DoesNotExist as exc:
            raise NotFoundError("Документ не найден.", code="document_not_found") from exc
        url = get_storage().signed_url(doc.storage_key, doc.original_filename, settings.SIGNED_URL_TTL_SECONDS)
        audit.record(action="professional.qualification_downloaded", entity_type="professional",
                     entity_id=doc.profile_id, actor=request.user, metadata={"document_id": str(doc.pk)}, ip=_ip(request))
        return Response({"url": url})


class AdminProfessionalReviewView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, pk):
        try:
            profile = ProfessionalProfile.objects.get(pk=pk)
        except ProfessionalProfile.DoesNotExist as exc:
            raise NotFoundError("Специалист не найден.", code="professional_not_found") from exc
        data = ProfessionalReviewSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        profile = services.review_profile(profile=profile, admin=request.user, status=data.validated_data["status"],
                                          reason=data.validated_data["reason"], ip=_ip(request))
        return Response(ProfessionalPublicSerializer(profile).data)


def _deal_or_404(request, pk) -> Deal:
    try:
        deal = Deal.objects.get(pk=pk)
    except Deal.DoesNotExist as exc:
        raise NotFoundError("Сделка не найдена.", code="deal_not_found") from exc
    if not can_read_deal(user=request.user, deal=deal):
        raise NotFoundError("Сделка не найдена.", code="deal_not_found")
    return deal


def _assignment_or_404(request, pk) -> ProfessionalAssignment:
    try:
        assignment = ProfessionalAssignment.objects.select_related("deal", "professional__user").get(pk=pk)
    except ProfessionalAssignment.DoesNotExist as exc:
        raise NotFoundError("Назначение не найдено.", code="assignment_not_found") from exc
    if not can_read_deal(user=request.user, deal=assignment.deal):
        raise NotFoundError("Назначение не найдено.", code="assignment_not_found")
    return assignment
