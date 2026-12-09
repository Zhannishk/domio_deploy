from django.conf import settings
from rest_framework import serializers

from apps.documents.storage import get_storage
from apps.listings.models import Listing, ListingPhoto, PublisherType
from apps.properties.serializers import PropertySerializer


class ListingPhotoSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = ListingPhoto
        fields = ["id", "position", "url"]
        read_only_fields = fields

    def get_url(self, obj) -> str:
        # Short-lived signed URL. Storage keys and permanent URLs are never returned.
        return get_storage().signed_url(obj.storage_key, obj.original_filename, settings.SIGNED_URL_TTL_SECONDS)


class ListingListSerializer(serializers.ModelSerializer):
    property = PropertySerializer(read_only=True)
    cover_photo = serializers.SerializerMethodField()

    class Meta:
        model = Listing
        fields = [
            "id", "property", "price", "currency", "status", "verification_status",
            "publisher_type", "published_at", "cover_photo",
        ]
        read_only_fields = fields

    def get_cover_photo(self, obj):
        photo = next(iter(obj.photos.all()), None)
        return ListingPhotoSerializer(photo).data["url"] if photo else None


class ListingDetailSerializer(serializers.ModelSerializer):
    property = PropertySerializer(read_only=True)
    photos = ListingPhotoSerializer(many=True, read_only=True)
    is_owner = serializers.SerializerMethodField()

    class Meta:
        model = Listing
        fields = [
            "id", "property", "publisher_type", "contact_person", "contact_phone", "price", "currency",
            "description", "status", "verification_status", "moderation_status", "moderation_comment",
            "published_at", "expires_at", "photos", "is_owner", "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_is_owner(self, obj) -> bool:
        request = self.context.get("request")
        return bool(request and request.user.is_authenticated and obj.publisher_id == request.user.pk)


class ListingWriteSerializer(serializers.Serializer):
    """Creation and edit payload. Property fields are nested under `property`."""

    publisher_type = serializers.ChoiceField(choices=PublisherType.choices)
    contact_person = serializers.CharField(max_length=150)
    contact_phone = serializers.CharField(max_length=20)
    price = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=1)
    currency = serializers.ChoiceField(choices=["KZT", "USD"], default="KZT")
    description = serializers.CharField(max_length=5000, allow_blank=True, required=False)
    property = PropertySerializer()


class ListingUpdateSerializer(serializers.Serializer):
    price = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=1, required=False)
    description = serializers.CharField(max_length=5000, allow_blank=True, required=False)
    contact_person = serializers.CharField(max_length=150, required=False)
    contact_phone = serializers.CharField(max_length=20, required=False)
    currency = serializers.ChoiceField(choices=["KZT", "USD"], required=False)
