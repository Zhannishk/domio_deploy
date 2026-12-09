from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters as drf_filters
from rest_framework import generics, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import DomainError, NotFoundError, PermissionDeniedError
from apps.documents.validation import validate_photo_upload
from apps.listings import services
from apps.listings.filters import ListingFilter, public_listings_queryset
from apps.listings.models import Listing, ListingPhoto
from apps.listings.serializers import (
    ListingDetailSerializer,
    ListingListSerializer,
    ListingUpdateSerializer,
    ListingWriteSerializer,
)
from apps.properties.serializers import PropertySerializer
from apps.roles.permissions import IsSellerLike


def _ip(request):
    return request.META.get("REMOTE_ADDR")


RANGE_FILTERS = [
    ("rooms_min", "rooms_max", "Количество комнат"),
    ("price_min", "price_max", "Цена"),
    ("area_min", "area_max", "Площадь"),
    ("floor_min", "floor_max", "Этаж"),
]


class PublicListingListView(generics.ListAPIView):
    """Public catalogue: only ACTIVE, moderation-approved listings."""

    serializer_class = ListingListSerializer
    permission_classes = [AllowAny]
    filter_backends = [DjangoFilterBackend, drf_filters.OrderingFilter]
    filterset_class = ListingFilter
    ordering = ["-published_at"]

    def list(self, request, *args, **kwargs):
        from decimal import Decimal, InvalidOperation

        for low_key, high_key, label in RANGE_FILTERS:
            low, high = request.query_params.get(low_key), request.query_params.get(high_key)
            if not low or not high:
                continue
            try:
                if Decimal(low) > Decimal(high):
                    raise DomainError(f"«{label}»: значение «от» не может быть больше «до».", code="invalid_range")
            except InvalidOperation:
                continue  # the filterset reports malformed numbers itself
        return super().list(request, *args, **kwargs)

    def get_queryset(self):
        return public_listings_queryset()


class ListingCreateView(generics.CreateAPIView):
    """Seller or realtor creates a DRAFT listing. The property record is created with it."""

    permission_classes = [IsSellerLike]
    serializer_class = ListingWriteSerializer

    def create(self, request, *args, **kwargs):
        serializer = ListingWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        property_data = data.pop("property")
        listing = services.create_listing(
            publisher=request.user,
            property_data=property_data,
            listing_data=data,
            ip=_ip(request),
        )
        return Response(ListingDetailSerializer(listing, context={"request": request}).data,
                        status=status.HTTP_201_CREATED)


class MyListingsView(generics.ListAPIView):
    serializer_class = ListingListSerializer
    permission_classes = [IsSellerLike]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["status"]

    def get_queryset(self):
        return Listing.objects.filter(publisher=self.request.user).select_related("property").prefetch_related("photos")


class ListingDetailView(generics.RetrieveUpdateAPIView):
    """Public detail for visible listings. The publisher sees their own listing in any status."""

    def get_permissions(self):
        return [IsAuthenticated()] if self.request.method != "GET" else [AllowAny()]

    def get_object(self):
        # Read access also covers the parties of a deal on this listing; updates stay with the publisher.
        return services.get_visible_listing(pk=self.kwargs["pk"], user=self.request.user, allow_deal_parties=True)

    def get_serializer_class(self):
        return ListingUpdateSerializer if self.request.method in ("PATCH", "PUT") else ListingDetailSerializer

    def retrieve(self, request, *args, **kwargs):
        listing = self.get_object()
        return Response(ListingDetailSerializer(listing, context={"request": request}).data)

    def update(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            raise PermissionDeniedError("Требуется вход.")
        serializer = ListingUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        listing = services.get_visible_listing(pk=self.kwargs["pk"], user=request.user)
        listing = services.update_listing(listing=listing, user=request.user, data=dict(serializer.validated_data), ip=_ip(request))
        return Response(ListingDetailSerializer(listing, context={"request": request}).data)


class ListingSubmitView(APIView):
    permission_classes = [IsSellerLike]

    def post(self, request, pk):
        listing = _own_listing_or_404(pk, request.user)
        listing = services.submit_for_moderation(listing=listing, user=request.user, ip=_ip(request))
        return Response(ListingDetailSerializer(listing, context={"request": request}).data)


class ListingArchiveView(APIView):
    permission_classes = [IsSellerLike]

    def post(self, request, pk):
        listing = _own_listing_or_404(pk, request.user)
        listing = services.archive_listing(listing=listing, user=request.user, ip=_ip(request))
        return Response(ListingDetailSerializer(listing, context={"request": request}).data)


class ListingPhotoUploadView(APIView):
    permission_classes = [IsSellerLike]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, pk):
        listing = _own_listing_or_404(pk, request.user)
        files = request.FILES.getlist("files") or request.FILES.getlist("file")
        if not files:
            raise DomainError("Прикрепите хотя бы один файл в поле 'files'.", code="file_required")
        # Validate every file before storing any, so a bad file does not leave a partial upload behind.
        uploads = [validate_photo_upload(file.name, file.read()) for file in files]
        photos = [
            services.add_photo(listing=listing, user=request.user, upload=upload, ip=_ip(request))
            for upload in uploads
        ]
        return Response(
            {"photos": [{"id": str(photo.pk), "position": photo.position} for photo in photos]},
            status=status.HTTP_201_CREATED,
        )


class ListingPhotoDeleteView(APIView):
    permission_classes = [IsSellerLike]

    def delete(self, request, pk, photo_pk):
        _own_listing_or_404(pk, request.user)
        try:
            photo = ListingPhoto.objects.get(pk=photo_pk, listing_id=pk)
        except ListingPhoto.DoesNotExist as exc:
            raise NotFoundError("Фотография не найдена.", code="photo_not_found") from exc
        services.delete_photo(photo=photo, user=request.user, ip=_ip(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class ListingSoldOutsideView(APIView):
    permission_classes = [IsSellerLike]

    def post(self, request, pk):
        listing = _own_listing_or_404(pk, request.user)
        listing = services.set_listing_sold_manually(listing=listing, user=request.user, ip=_ip(request))
        return Response(ListingDetailSerializer(listing, context={"request": request}).data)


def _own_listing_or_404(pk, user) -> Listing:
    try:
        listing = Listing.objects.select_related("property", "publisher").get(pk=pk, publisher=user)
    except Listing.DoesNotExist as exc:
        raise NotFoundError("Объявление не найдено.", code="listing_not_found") from exc
    return listing


class PropertyPreviewView(APIView):
    """Read a property by listing for the edit form."""

    permission_classes = [IsSellerLike]

    def get(self, request, pk):
        listing = _own_listing_or_404(pk, request.user)
        return Response(PropertySerializer(listing.property).data)


