from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from apps.accounts.models import User
from apps.roles.models import SELF_ASSIGNABLE_ROLE_CODES
from apps.roles.services import user_role_codes


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, min_length=10, max_length=128)
    full_name = serializers.CharField(max_length=150)
    roles = serializers.ListField(
        child=serializers.ChoiceField(choices=sorted(SELF_ASSIGNABLE_ROLE_CODES)),
        required=False,
        default=list,
        allow_empty=True,
    )
    # Optional: apply to become a lawyer, appraiser or notary. The role is granted only after DOMIO verifies the applicant.
    professional_category = serializers.ChoiceField(
        choices=["LAWYER", "APPRAISER", "NOTARY"], required=False, allow_null=True, allow_blank=True, default=None,
    )

    def validate_password(self, value):
        validate_password(value)
        return value


class EmailTokenObtainSerializer(TokenObtainPairSerializer):
    """Login by email. Simple JWT's username field is mapped to email."""

    username_field = User.USERNAME_FIELD

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data


class UserSerializer(serializers.ModelSerializer):
    roles = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "phone", "roles", "is_active", "date_joined"]
        read_only_fields = ["id", "email", "roles", "is_active", "date_joined"]

    def get_roles(self, obj) -> list[str]:
        return sorted(user_role_codes(obj))


class ProfileUpdateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150, required=False)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()
