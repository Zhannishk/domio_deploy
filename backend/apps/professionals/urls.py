from django.urls import path

from apps.professionals.views import (
    AdminProfessionalQueueView,
    AdminQualificationDownloadView,
    AdminProfessionalReviewView,
    AssignmentApproveView,
    AssignmentRevokeView,
    DealAssignmentsView,
    DealInvitationsView,
    InvitationCreateView,
    InvitationRespondView,
    MyAssignmentsView,
    MyInvitationsView,
    MyProfessionalProfileView,
    ProfessionalCatalogView,
    ProfessionalDetailView,
    QualificationDocumentUploadView,
)

urlpatterns = [
    path("professionals/", ProfessionalCatalogView.as_view(), name="professionals-list"),
    path("professionals/<uuid:pk>/", ProfessionalDetailView.as_view(), name="professionals-detail"),
    path("professionals/me/", MyProfessionalProfileView.as_view(), name="professionals-me"),
    path("professionals/me/qualification-documents/", QualificationDocumentUploadView.as_view(), name="professionals-qualification-upload"),
    path("professionals/invitations/mine/", MyInvitationsView.as_view(), name="professional-invitations-mine"),
    path("professionals/invitations/<uuid:pk>/respond/", InvitationRespondView.as_view(), name="professional-invitation-respond"),
    path("professionals/assignments/mine/", MyAssignmentsView.as_view(), name="professional-assignments-mine"),
    path("deals/<uuid:pk>/invitations/", DealInvitationsView.as_view(), name="deal-invitations"),
    path("deals/<uuid:pk>/invitations/create/", InvitationCreateView.as_view(), name="deal-invitation-create"),
    path("deals/<uuid:pk>/assignments/", DealAssignmentsView.as_view(), name="deal-assignments"),
    path("assignments/<uuid:pk>/approve/", AssignmentApproveView.as_view(), name="assignment-approve"),
    path("assignments/<uuid:pk>/revoke/", AssignmentRevokeView.as_view(), name="assignment-revoke"),
    path("admin-api/professionals/pending/", AdminProfessionalQueueView.as_view(), name="admin-professionals-pending"),
    path("admin-api/professionals/<uuid:pk>/review/", AdminProfessionalReviewView.as_view(), name="admin-professional-review"),
    path("admin-api/professionals/qualification-documents/<uuid:pk>/download-link/", AdminQualificationDownloadView.as_view(),
         name="admin-qualification-download"),
]
