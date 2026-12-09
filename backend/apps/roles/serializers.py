from rest_framework import serializers

from apps.roles.models import Role, RoleCode


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ["id", "code", "name"]
        read_only_fields = fields


class RoleAssignSerializer(serializers.Serializer):
    code = serializers.ChoiceField(choices=RoleCode.choices)
