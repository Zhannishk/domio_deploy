from django.urls import include, path

from apps.deals.admin_views import AdminDealCountsView, AdminDealOverviewView

urlpatterns = [
    path("auth/", include("apps.accounts.urls")),
    path("users/", include("apps.accounts.user_urls")),
    path("roles/", include("apps.roles.urls")),
    path("", include("apps.properties.urls")),
    path("", include("apps.listings.urls")),
    path("", include("apps.deals.urls")),
    path("", include("apps.professionals.urls")),
    path("", include("apps.documents.urls")),
    path("", include("apps.notifications.urls")),
    path("", include("apps.subscriptions.urls")),
    path("admin-api/", include("apps.accounts.admin_urls")),
    path("admin-api/deals/", AdminDealOverviewView.as_view(), name="admin-deals"),
    path("admin-api/deals/counts/", AdminDealCountsView.as_view(), name="admin-deals-counts"),
    path("admin-api/", include("apps.moderation.urls")),
    path("admin-api/", include("apps.audit.urls")),
    path("admin-api/", include("apps.verification.urls")),
]
