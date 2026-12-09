from rest_framework import generics
from rest_framework.permissions import AllowAny

from apps.roles.models import Role
from apps.roles.serializers import RoleSerializer


class RoleListView(generics.ListAPIView):
    """Public list of role codes so the UI can label them. Roles are never self-assigned here."""

    serializer_class = RoleSerializer
    pagination_class = None
    permission_classes = [AllowAny]
    queryset = Role.objects.order_by("code")
