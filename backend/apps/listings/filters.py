import django_filters as filters
from django.db.models import Q

from apps.listings.models import Listing, ListingStatus, ModerationStatus, VerificationStatus


class ListingFilter(filters.FilterSet):
    city = filters.CharFilter(field_name="property__city", lookup_expr="iexact")
    district = filters.CharFilter(field_name="property__district", lookup_expr="icontains")
    rooms = filters.NumberFilter(field_name="property__rooms")
    rooms_min = filters.NumberFilter(field_name="property__rooms", lookup_expr="gte")
    rooms_max = filters.NumberFilter(field_name="property__rooms", lookup_expr="lte")
    price_min = filters.NumberFilter(field_name="price", lookup_expr="gte")
    price_max = filters.NumberFilter(field_name="price", lookup_expr="lte")
    area_min = filters.NumberFilter(field_name="property__total_area", lookup_expr="gte")
    area_max = filters.NumberFilter(field_name="property__total_area", lookup_expr="lte")
    floor_min = filters.NumberFilter(field_name="property__floor", lookup_expr="gte")
    floor_max = filters.NumberFilter(field_name="property__floor", lookup_expr="lte")
    verified_only = filters.BooleanFilter(method="filter_verified_only")
    q = filters.CharFilter(method="filter_search")
    ordering = filters.OrderingFilter(
        fields={
            "price": "price",
            "published_at": "published_at",
            "created_at": "created_at",
            "property__total_area": "area",
        },
        field_labels={"price": "Цена", "published_at": "Дата публикации", "property__total_area": "Площадь"},
    )

    class Meta:
        model = Listing
        fields = []

    def filter_verified_only(self, queryset, name, value):
        return queryset.filter(verification_status=VerificationStatus.VERIFIED) if value else queryset

    def filter_search(self, queryset, name, value):
        value = (value or "").strip()
        if not value:
            return queryset
        return queryset.filter(
            Q(property__address__icontains=value)
            | Q(property__district__icontains=value)
            | Q(description__icontains=value)
        )


def public_listings_queryset():
    return Listing.objects.filter(
        status=ListingStatus.ACTIVE,
        moderation_status=ModerationStatus.APPROVED,
    ).select_related("property").prefetch_related("photos")
