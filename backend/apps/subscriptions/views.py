from rest_framework import generics, serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import NotFoundError
from apps.listings.models import Listing
from apps.roles.permissions import IsAdmin
from apps.subscriptions import services
from apps.subscriptions.models import ListingPromotion, PromotionKind, SubscriptionPlan
from apps.subscriptions.payments import get_payment_provider


class PlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubscriptionPlan
        fields = ["id", "code", "name", "price", "currency", "active_listing_limit", "promotion_allowed", "is_active"]
        read_only_fields = ["id"]


class PromotionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ListingPromotion
        fields = ["id", "kind", "status", "starts_at", "ends_at", "created_at"]
        read_only_fields = fields


class PromotionRequestSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=PromotionKind.choices)
    days = serializers.IntegerField(min_value=1, max_value=90)


class PublicPlanListView(generics.ListAPIView):
    serializer_class = PlanSerializer
    permission_classes = [AllowAny]
    pagination_class = None

    def get_queryset(self):
        return SubscriptionPlan.objects.filter(is_active=True)


class MySubscriptionView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        plan = services.current_plan_for(request.user)
        return Response({"plan": PlanSerializer(plan).data})


class PromotionRequestView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        try:
            listing = Listing.objects.get(pk=pk)
        except Listing.DoesNotExist as exc:
            raise NotFoundError("Объявление не найдено.", code="listing_not_found") from exc
        data = PromotionRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.request_paid_promotion(listing=listing, user=request.user, kind=data.validated_data["kind"],
                                        days=data.validated_data["days"])
        return Response(status=status.HTTP_202_ACCEPTED)


class CheckoutView(APIView):
    """Checkout endpoint. Returns 503 until a payment provider is configured. Never marks anything paid."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        get_payment_provider()
        return Response({"detail": "not_implemented"}, status=status.HTTP_501_NOT_IMPLEMENTED)


class PaymentWebhookView(APIView):
    """Provider callback. Must verify the signature before changing any state."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        get_payment_provider()
        return Response({"detail": "not_implemented"}, status=status.HTTP_501_NOT_IMPLEMENTED)


class AdminPlanListCreateView(generics.ListCreateAPIView):
    serializer_class = PlanSerializer
    permission_classes = [IsAdmin]
    queryset = SubscriptionPlan.objects.all()
    pagination_class = None


class AdminGrantSubscriptionView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, pk):
        from apps.accounts.models import User

        try:
            user = User.objects.get(pk=pk)
            plan = SubscriptionPlan.objects.get(pk=request.data.get("plan_id"))
        except (User.DoesNotExist, SubscriptionPlan.DoesNotExist) as exc:
            raise NotFoundError("Пользователь или тариф не найден.", code="not_found") from exc
        sub = services.grant_subscription(user=user, plan=plan, admin=request.user, ip=request.META.get("REMOTE_ADDR"))
        return Response({"id": str(sub.pk), "plan": plan.code}, status=status.HTTP_201_CREATED)


class AdminGrantPromotionView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, pk):
        try:
            listing = Listing.objects.get(pk=pk)
        except Listing.DoesNotExist as exc:
            raise NotFoundError("Объявление не найдено.", code="listing_not_found") from exc
        data = PromotionRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        promo = services.grant_promotion(listing=listing, admin=request.user, kind=data.validated_data["kind"],
                                         days=data.validated_data["days"], ip=request.META.get("REMOTE_ADDR"))
        return Response(PromotionSerializer(promo).data, status=status.HTTP_201_CREATED)
