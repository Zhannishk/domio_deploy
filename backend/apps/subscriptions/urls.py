from django.urls import path

from apps.subscriptions.views import (
    AdminGrantPromotionView,
    AdminGrantSubscriptionView,
    AdminPlanListCreateView,
    CheckoutView,
    MySubscriptionView,
    PaymentWebhookView,
    PromotionRequestView,
    PublicPlanListView,
)

urlpatterns = [
    path("subscriptions/plans/", PublicPlanListView.as_view(), name="subscription-plans"),
    path("subscriptions/me/", MySubscriptionView.as_view(), name="subscription-me"),
    path("subscriptions/checkout/", CheckoutView.as_view(), name="subscription-checkout"),
    path("listings/<uuid:pk>/promotions/", PromotionRequestView.as_view(), name="listing-promotion-request"),
    path("payments/webhook/", PaymentWebhookView.as_view(), name="payments-webhook"),
    path("admin-api/subscription-plans/", AdminPlanListCreateView.as_view(), name="admin-plans"),
    path("admin-api/users/<uuid:pk>/subscription/", AdminGrantSubscriptionView.as_view(), name="admin-grant-subscription"),
    path("admin-api/listings/<uuid:pk>/promotions/", AdminGrantPromotionView.as_view(), name="admin-grant-promotion"),
]
