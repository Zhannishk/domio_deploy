from django.urls import path

from apps.verification.views import OwnershipDecisionView, RepresentationDecisionView, VerificationQueueView

urlpatterns = [
    path("verification/queue/", VerificationQueueView.as_view(), name="admin-verification-queue"),
    path("verification/ownership/<uuid:pk>/decision/", OwnershipDecisionView.as_view(), name="admin-ownership-decision"),
    path(
        "verification/representation/<uuid:pk>/decision/",
        RepresentationDecisionView.as_view(),
        name="admin-representation-decision",
    ),
]
