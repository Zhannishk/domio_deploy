from django.urls import path

from apps.accounts.admin_views import AdminUserListView, AdminUserRoleView, AdminUserStatusView

urlpatterns = [
    path("users/", AdminUserListView.as_view(), name="admin-users"),
    path("users/<uuid:pk>/roles/", AdminUserRoleView.as_view(), name="admin-user-roles"),
    path("users/<uuid:pk>/status/", AdminUserStatusView.as_view(), name="admin-user-status"),
]
