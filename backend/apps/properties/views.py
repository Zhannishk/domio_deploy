from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import NotFoundError
from apps.properties import services
from apps.properties.models import Property, PropertyOwnership, PropertyRepresentation
from apps.properties.serializers import PropertySerializer
from apps.roles.permissions import IsSellerLike


def _ip(request):
    return request.META.get("REMOTE_ADDR")


class PropertyDetailView(generics.RetrieveUpdateAPIView):
    """Read is open to any authenticated user. Edit requires a verified owner or representative."""

    serializer_class = PropertySerializer
    queryset = Property.objects.all()

    def perform_update(self, serializer):
        services.ensure_property_editor(prop=self.get_object(), user=self.request.user)
        serializer.save()


class OwnershipClaimView(APIView):
    permission_classes = [IsSellerLike]

    def post(self, request, pk):
        from apps.documents.models import Document
        from apps.common.exceptions import DomainError

        try:
            prop = Property.objects.get(pk=pk)
        except Property.DoesNotExist as exc:
            raise NotFoundError("Объект не найден.", code="property_not_found") from exc

        evidence_id = request.data.get("evidence_id")
        evidence = None
        if evidence_id:
            evidence = Document.objects.filter(pk=evidence_id, uploaded_by=request.user).first()
            if evidence is None:
                raise DomainError("Документ-основание не найден.", code="evidence_not_found")

        share = request.data.get("share", 100)
        claim = services.claim_ownership(prop=prop, user=request.user, share=share, evidence=evidence, ip=_ip(request))
        return Response({"id": str(claim.pk), "status": claim.status}, status=status.HTTP_201_CREATED)


class RepresentationClaimView(APIView):
    permission_classes = [IsSellerLike]

    def post(self, request, pk):
        from apps.documents.models import Document
        from apps.common.exceptions import DomainError

        try:
            prop = Property.objects.get(pk=pk)
        except Property.DoesNotExist as exc:
            raise NotFoundError("Объект не найден.", code="property_not_found") from exc

        mandate_id = request.data.get("mandate_document_id")
        mandate = None
        if mandate_id:
            mandate = Document.objects.filter(pk=mandate_id, uploaded_by=request.user).first()
            if mandate is None:
                raise DomainError("Документ-мандат не найден.", code="mandate_not_found")

        claim = services.claim_representation(prop=prop, user=request.user, mandate=mandate, ip=_ip(request))
        return Response({"id": str(claim.pk), "status": claim.status}, status=status.HTTP_201_CREATED)
