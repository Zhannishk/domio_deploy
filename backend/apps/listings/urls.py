from django.urls import path

from apps.listings.views import (
    ListingArchiveView,
    ListingCreateView,
    ListingDetailView,
    ListingPhotoDeleteView,
    ListingPhotoUploadView,
    ListingSoldOutsideView,
    ListingSubmitView,
    MyListingsView,
    PublicListingListView,
    PropertyPreviewView,
)

urlpatterns = [
    path("listings/", PublicListingListView.as_view(), name="listings-list"),
    path("listings/create/", ListingCreateView.as_view(), name="listings-create"),
    path("listings/mine/", MyListingsView.as_view(), name="listings-mine"),
    path("listings/<uuid:pk>/", ListingDetailView.as_view(), name="listings-detail"),
    path("listings/<uuid:pk>/submit/", ListingSubmitView.as_view(), name="listings-submit"),
    path("listings/<uuid:pk>/archive/", ListingArchiveView.as_view(), name="listings-archive"),
    path("listings/<uuid:pk>/sold-outside/", ListingSoldOutsideView.as_view(), name="listings-sold-outside"),
    path("listings/<uuid:pk>/photos/", ListingPhotoUploadView.as_view(), name="listings-photo-upload"),
    path("listings/<uuid:pk>/photos/<uuid:photo_pk>/", ListingPhotoDeleteView.as_view(), name="listings-photo-delete"),
    path("listings/<uuid:pk>/property/", PropertyPreviewView.as_view(), name="listings-property"),
]
