from rest_framework import serializers

from apps.accounts.serializers import UserSerializer
from apps.deals.models import DealPayment, DisputeProposal
from apps.deals.models import (
    Deal,
    DealActivity,
    DealComment,
    DealParticipant,
    DealRequest,
    DealTask,
    DealTermsVersion,
    PaymentMethod,
)
from apps.listings.models import Currency
from apps.listings.serializers import ListingDetailSerializer


class DealRequestCreateSerializer(serializers.Serializer):
    proposed_price = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=1)
    message = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")


class DealRequestSerializer(serializers.ModelSerializer):
    listing_id = serializers.UUIDField(source="listing.id", read_only=True)
    listing = ListingDetailSerializer(read_only=True)
    buyer = UserSerializer(read_only=True)

    class Meta:
        model = DealRequest
        fields = ["id", "listing_id", "listing", "buyer", "proposed_price", "message", "status", "expires_at",
                  "responded_at", "deal", "created_at"]
        read_only_fields = fields


class RejectReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class DealParticipantSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = DealParticipant
        fields = ["id", "role", "user"]
        read_only_fields = fields


class DealTermsSerializer(serializers.ModelSerializer):
    class Meta:
        model = DealTermsVersion
        fields = [
            "id", "version_number", "status", "price", "currency", "payment_method",
            "payment_conditions", "deposit_conditions", "mortgage_details", "handover_date",
            "vacating_date", "included_items", "additional_conditions", "created_at",
        ]
        read_only_fields = ["id", "version_number", "status", "created_at"]


class DealTermsProposalSerializer(serializers.Serializer):
    price = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=1)
    currency = serializers.ChoiceField(choices=Currency.values, default=Currency.KZT)
    payment_method = serializers.ChoiceField(choices=PaymentMethod.values)
    payment_conditions = serializers.CharField(required=False, allow_blank=True, default="")
    deposit_conditions = serializers.CharField(required=False, allow_blank=True, default="")
    mortgage_details = serializers.CharField(required=False, allow_blank=True, default="")
    handover_date = serializers.DateField(required=False, allow_null=True, default=None)
    vacating_date = serializers.DateField(required=False, allow_null=True, default=None)
    included_items = serializers.CharField(required=False, allow_blank=True, default="")
    additional_conditions = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        if attrs.get("payment_method") == PaymentMethod.MORTGAGE and not attrs.get("mortgage_details"):
            raise serializers.ValidationError({"mortgage_details": "Укажите параметры ипотеки."})
        h, v = attrs.get("handover_date"), attrs.get("vacating_date")
        if h and v and v > h:
            raise serializers.ValidationError({"vacating_date": "Освобождение не может быть позже передачи."})
        return attrs


class DealTaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = DealTask
        fields = ["id", "stage", "title", "mandatory", "status", "assigned_to", "due_date",
                  "completed_at", "completed_by", "created_at"]
        read_only_fields = ["id", "status", "completed_at", "completed_by", "created_at"]


class DealTaskCreateSerializer(serializers.Serializer):
    stage = serializers.CharField(max_length=40)
    title = serializers.CharField(max_length=200)
    mandatory = serializers.BooleanField(default=True)
    due_date = serializers.DateField(required=False, allow_null=True, default=None)
    assigned_to = serializers.UUIDField(required=False, allow_null=True, default=None)


class DealActivitySerializer(serializers.ModelSerializer):
    actor = UserSerializer(read_only=True)

    class Meta:
        model = DealActivity
        fields = ["id", "action", "payload", "actor", "created_at"]
        read_only_fields = fields


class DealCommentSerializer(serializers.ModelSerializer):
    author = UserSerializer(read_only=True)

    class Meta:
        model = DealComment
        fields = ["id", "body", "author", "task", "terms", "document", "created_at"]
        read_only_fields = ["id", "author", "created_at"]


class DealCommentCreateSerializer(serializers.Serializer):
    body = serializers.CharField(max_length=2000)
    task = serializers.UUIDField(required=False, allow_null=True, default=None)
    terms = serializers.UUIDField(required=False, allow_null=True, default=None)
    document = serializers.UUIDField(required=False, allow_null=True, default=None)


class DealSerializer(serializers.ModelSerializer):
    listing_id = serializers.UUIDField(source="listing.id", read_only=True)
    buyer = UserSerializer(read_only=True)
    seller = UserSerializer(read_only=True)
    current_terms = DealTermsSerializer(read_only=True)
    participants = DealParticipantSerializer(many=True, read_only=True)
    is_terminal = serializers.BooleanField(read_only=True)

    class Meta:
        model = Deal
        fields = [
            "id", "listing_id", "status", "is_terminal", "buyer", "seller", "current_terms",
            "participants", "cancel_reason", "dispute_reason", "completed_at", "cancelled_at",
            "deposit_due_at", "deposit_confirmed_at", "cancel_fault",
            "created_at", "updated_at",
        ]
        read_only_fields = fields


class DealTransitionSerializer(serializers.Serializer):
    status = serializers.CharField()
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class TermsApprovalSerializer(serializers.Serializer):
    approved = serializers.BooleanField()
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class DealPaymentSerializer(serializers.ModelSerializer):
    payer = UserSerializer(read_only=True)
    payee = UserSerializer(read_only=True)
    receipt_document_id = serializers.SerializerMethodField()
    receipt_title = serializers.SerializerMethodField()

    class Meta:
        model = DealPayment
        fields = ["id", "kind", "status", "amount", "payer", "payee", "receipt_document_id", "receipt_title",
                  "claimed_at", "confirmed_at", "created_at"]
        read_only_fields = fields

    def get_receipt_document_id(self, obj):
        return str(obj.receipt_document_id) if obj.receipt_document_id else None

    def get_receipt_title(self, obj):
        return obj.receipt_document.title if obj.receipt_document_id else None


class DisputeProposalSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = DisputeProposal
        fields = ["id", "user", "role", "fault", "comment", "created_at"]
        read_only_fields = fields


class PaymentClaimSerializer(serializers.Serializer):
    receipt_version_id = serializers.UUIDField()


class DisputeCancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=500)
    fault = serializers.ChoiceField(choices=["BUYER", "SELLER", "NONE"])


class DisputeProposalInputSerializer(serializers.Serializer):
    fault = serializers.ChoiceField(choices=["BUYER", "SELLER", "NONE"])
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
