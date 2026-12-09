from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import NotFoundError
from apps.properties.models import PropertyOwnership, PropertyRepresentation
from apps.roles.permissions import IsAdmin
from apps.verification import services


class ClaimDecisionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=["VERIFIED", "REJECTED"])
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


def _document_info(document):
    """Document id, title and latest version id, so the admin can open the file through the download link."""
    if document is None:
        return {"document_id": None, "document_title": "", "version_id": None}
    version = document.versions.first()  # ordered by -version_number
    return {
        "document_id": str(document.pk),
        "document_title": document.title,
        "version_id": str(version.pk) if version else None,
    }


class VerificationQueueView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        queues = services.pending_claims()
        return Response({
            "ownership": [
                {"id": str(c.pk), "property_id": str(c.property_id), "address": c.property.address,
                 "district": c.property.district, "owner": c.owner.email, "owner_name": c.owner.full_name,
                 "status": c.status, "share": str(c.share), **_document_info(c.evidence)}
                for c in queues["ownership"][:200]
            ],
            "representation": [
                {"id": str(c.pk), "property_id": str(c.property_id), "address": c.property.address,
                 "district": c.property.district, "representative": c.representative.email,
                 "representative_name": c.representative.full_name, "status": c.status,
                 **_document_info(c.mandate_document)}
                for c in queues["representation"][:200]
            ],
        })


class OwnershipDecisionView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, pk):
        if not PropertyOwnership.objects.filter(pk=pk).exists():
            raise NotFoundError("Заявка не найдена.", code="claim_not_found")
        data = ClaimDecisionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        claim = services.review_ownership(claim_id=pk, admin=request.user, decision=data.validated_data["decision"],
                                          comment=data.validated_data["comment"], ip=request.META.get("REMOTE_ADDR"))
        return Response({"id": str(claim.pk), "status": claim.status})


class RepresentationDecisionView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, pk):
        if not PropertyRepresentation.objects.filter(pk=pk).exists():
            raise NotFoundError("Заявка не найдена.", code="claim_not_found")
        data = ClaimDecisionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        claim = services.review_representation(claim_id=pk, admin=request.user, decision=data.validated_data["decision"],
                                               comment=data.validated_data["comment"], ip=request.META.get("REMOTE_ADDR"))
        return Response({"id": str(claim.pk), "status": claim.status})
