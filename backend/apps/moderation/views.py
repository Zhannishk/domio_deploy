from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import serializers

from apps.audit.models import AuditLog
from apps.common.exceptions import NotFoundError
from apps.listings.models import Listing
from apps.listings.serializers import ListingDetailSerializer
from apps.moderation import services
from apps.roles.permissions import IsAdmin

# Actions that describe what happened to a listing, in the order a moderator needs to read them.
HISTORY_ACTIONS = [
    "listing.created", "listing.updated", "listing.photo_added", "listing.photo_removed",
    "listing.submitted", "listing.approved", "listing.rejected", "listing.archived", "listing.sold_outside",
]


class ListingHistoryView(APIView):
    """Admin-only trail of edits to one listing: who changed what, and the old and new values."""

    permission_classes = [IsAdmin]

    def get(self, request, pk):
        listing = _get_listing(pk)
        entries = (
            AuditLog.objects.filter(entity_type="listing", entity_id=str(listing.pk), action__in=HISTORY_ACTIONS)
            .select_related("actor")
            .order_by("created_at")
        )
        data = [
            {
                "action": entry.action,
                "actor_name": entry.actor.full_name if entry.actor else "",
                "created_at": entry.created_at,
                "changes": entry.metadata.get("changes", {}),
                "filename": entry.metadata.get("filename", ""),
                "comment": entry.metadata.get("comment", ""),
            }
            for entry in entries
        ]
        return Response({"results": data})


class ModerationQueueView(generics.ListAPIView):
    serializer_class = ListingDetailSerializer
    permission_classes = [IsAdmin]

    def get_queryset(self):
        return services.moderation_queue()


class ModerationDecisionSerializer(serializers.Serializer):
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class ModerationApproveView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, pk):
        listing = _get_listing(pk)
        serializer = ModerationDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        listing = services.approve_listing(
            listing=listing, admin=request.user, comment=serializer.validated_data["comment"],
            ip=request.META.get("REMOTE_ADDR"),
        )
        return Response({"id": str(listing.pk), "status": listing.status})


class ModerationRejectView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, pk):
        listing = _get_listing(pk)
        serializer = ModerationDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        listing = services.reject_listing(
            listing=listing, admin=request.user, comment=serializer.validated_data["comment"],
            ip=request.META.get("REMOTE_ADDR"),
        )
        return Response({"id": str(listing.pk), "status": listing.status})


def _get_listing(pk) -> Listing:
    try:
        return Listing.objects.get(pk=pk)
    except Listing.DoesNotExist as exc:
        raise NotFoundError("Объявление не найдено.", code="listing_not_found") from exc
