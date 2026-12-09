from rest_framework import generics, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import services
from apps.accounts.models import User
from apps.accounts.serializers import UserSerializer
from apps.common.exceptions import NotFoundError
from apps.roles.models import RoleCode
from apps.roles.permissions import IsAdmin
from apps.roles.services import grant_role, revoke_role


class AdminUserListView(generics.ListAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsAdmin]

    def get_queryset(self):
        qs = User.objects.all().order_by("-date_joined")
        q = self.request.query_params.get("q")
        if q:
            qs = qs.filter(email__icontains=q) | qs.filter(full_name__icontains=q)
        return qs


class RoleAssignmentSerializer(serializers.Serializer):
    code = serializers.ChoiceField(choices=RoleCode.choices)


class AdminUserRoleView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, pk):
        user = _user_or_404(pk)
        data = RoleAssignmentSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        grant_role(user=user, code=data.validated_data["code"], granted_by=request.user,
                   ip=request.META.get("REMOTE_ADDR"))
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)

    def delete(self, request, pk):
        user = _user_or_404(pk)
        data = RoleAssignmentSerializer(data=request.query_params)
        data.is_valid(raise_exception=True)
        revoke_role(user=user, code=data.validated_data["code"], revoked_by=request.user,
                    ip=request.META.get("REMOTE_ADDR"))
        return Response(UserSerializer(user).data)


class AdminUserStatusView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, pk):
        user = _user_or_404(pk)
        active = bool(request.data.get("active"))
        reason = str(request.data.get("reason", ""))
        user = services.set_account_active(target=user, active=active, actor=request.user, reason=reason,
                                           ip=request.META.get("REMOTE_ADDR"))
        return Response(UserSerializer(user).data)


def _user_or_404(pk) -> User:
    try:
        return User.objects.get(pk=pk)
    except User.DoesNotExist as exc:
        raise NotFoundError("Пользователь не найден.", code="user_not_found") from exc

