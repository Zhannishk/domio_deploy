from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.deals.models import Deal
from apps.deals.serializers import DealSerializer
from apps.roles.permissions import IsAdmin


class AdminDealOverviewView(generics.ListAPIView):
    serializer_class = DealSerializer
    permission_classes = [IsAdmin]

    def get_queryset(self):
        qs = Deal.objects.select_related("listing", "buyer", "seller", "current_terms").order_by("-created_at")
        status = self.request.query_params.get("status")
        if status:
            qs = qs.filter(status=status)
        return qs


class AdminDealCountsView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        from django.db.models import Count

        rows = Deal.objects.values("status").annotate(n=Count("id")).order_by("status")
        return Response({row["status"]: row["n"] for row in rows})

