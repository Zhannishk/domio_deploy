from django.urls import path

from apps.properties.views import OwnershipClaimView, PropertyDetailView, RepresentationClaimView

urlpatterns = [
    path("properties/<uuid:pk>/", PropertyDetailView.as_view(), name="property-detail"),
    path("properties/<uuid:pk>/ownership-claims/", OwnershipClaimView.as_view(), name="property-ownership-claim"),
    path(
        "properties/<uuid:pk>/representation-claims/",
        RepresentationClaimView.as_view(),
        name="property-representation-claim",
    ),
]
