from django.urls import path

from apps.documents.views import (
    DealDocumentListUploadView,
    DocumentDetailView,
    DocumentDownloadLinkView,
    DocumentReviewView,
    DocumentVersionUploadView,
    PropertyDocumentUploadView,
    SignedFileDownloadView,
)

urlpatterns = [
    path("deals/<uuid:pk>/documents/", DealDocumentListUploadView.as_view(), name="deal-documents"),
    path("properties/<uuid:pk>/documents/", PropertyDocumentUploadView.as_view(), name="property-document-upload"),
    path("documents/<uuid:pk>/", DocumentDetailView.as_view(), name="document-detail"),
    path("documents/<uuid:pk>/versions/", DocumentVersionUploadView.as_view(), name="document-version-upload"),
    path("documents/<uuid:pk>/review/", DocumentReviewView.as_view(), name="document-review"),
    path(
        "documents/<uuid:pk>/versions/<uuid:version_pk>/download-link/",
        DocumentDownloadLinkView.as_view(),
        name="document-download-link",
    ),
    path("files/signed/", SignedFileDownloadView.as_view(), name="files-signed-download"),
]
