from rest_framework import generics
from django_filters.rest_framework import DjangoFilterBackend

from apps.audit.models import AuditLog
from apps.audit.serializers import AuditLogSerializer
from apps.roles.permissions import IsAdmin


class AuditLogListView(generics.ListAPIView):
    """Admin-only, read-only view of the audit trail."""

    serializer_class = AuditLogSerializer
    permission_classes = [IsAdmin]
    queryset = AuditLog.objects.select_related("actor").all()
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["entity_type", "entity_id", "action", "actor"]
