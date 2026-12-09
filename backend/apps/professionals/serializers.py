from rest_framework import serializers

from apps.professionals.models import (
    ProfessionalAssignment,
    ProfessionalCategory,
    ProfessionalInvitation,
    ProfessionalProfile,
)


class ProfessionalPublicSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProfessionalProfile
        fields = ["id", "category", "display_name", "specializations", "description", "experience_years",
                  "city", "status", "contact_phone", "contact_email"]
        read_only_fields = fields


class QualificationDocumentSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    filename = serializers.CharField(source="original_filename", read_only=True)
    uploaded_at = serializers.DateTimeField(source="created_at", read_only=True)


class AdminProfessionalApplicationSerializer(serializers.ModelSerializer):
    """What the administrator needs to decide: the applicant, the profile and the qualification documents."""

    user_email = serializers.EmailField(source="user.email", read_only=True)
    user_name = serializers.CharField(source="user.full_name", read_only=True)
    documents = QualificationDocumentSerializer(source="qualification_documents", many=True, read_only=True)

    class Meta:
        model = ProfessionalProfile
        fields = ["id", "category", "display_name", "specializations", "description", "experience_years",
                  "city", "contact_phone", "contact_email", "status", "created_at", "user_email", "user_name",
                  "documents"]
        read_only_fields = fields


class ProfessionalWriteSerializer(serializers.Serializer):
    category = serializers.ChoiceField(choices=ProfessionalCategory.choices, required=False)
    display_name = serializers.CharField(max_length=150, required=False)
    specializations = serializers.CharField(max_length=300, required=False, allow_blank=True)
    description = serializers.CharField(max_length=3000, required=False, allow_blank=True)
    experience_years = serializers.IntegerField(min_value=0, max_value=80, required=False)
    city = serializers.CharField(max_length=80, required=False)
    contact_phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    contact_email = serializers.EmailField(required=False, allow_blank=True)


class InvitationCreateSerializer(serializers.Serializer):
    professional_id = serializers.UUIDField()
    message = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class InvitationSerializer(serializers.ModelSerializer):
    professional = ProfessionalPublicSerializer(read_only=True)

    class Meta:
        model = ProfessionalInvitation
        fields = ["id", "deal_id", "professional", "status", "message", "created_at", "responded_at"]
        read_only_fields = fields


class AssignmentSerializer(serializers.ModelSerializer):
    professional = ProfessionalPublicSerializer(read_only=True)

    class Meta:
        model = ProfessionalAssignment
        fields = ["id", "deal_id", "professional", "status", "buyer_approved_at", "seller_approved_at",
                  "activated_at", "revoked_at", "created_at"]
        read_only_fields = fields


class ProfessionalReviewSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["VERIFIED", "REJECTED", "SUSPENDED"])
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
