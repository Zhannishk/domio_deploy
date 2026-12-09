from django.urls import path

from apps.moderation.views import ListingHistoryView, ModerationApproveView, ModerationQueueView, ModerationRejectView

urlpatterns = [
    path("moderation/listings/", ModerationQueueView.as_view(), name="admin-moderation-queue"),
    path("moderation/listings/<uuid:pk>/history/", ListingHistoryView.as_view(), name="admin-moderation-history"),
    path("moderation/listings/<uuid:pk>/approve/", ModerationApproveView.as_view(), name="admin-moderation-approve"),
    path("moderation/listings/<uuid:pk>/reject/", ModerationRejectView.as_view(), name="admin-moderation-reject"),
]
