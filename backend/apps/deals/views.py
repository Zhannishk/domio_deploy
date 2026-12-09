from django.db.models import Q
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import NotFoundError
from apps.documents.models import Document, DocumentVersion
from apps.deals import services
from apps.deals.access import can_read_deal
from apps.deals.models import (
    Deal,
    DealActivity,
    DealComment,
    DealRequest,
    DealTask,
    DealTermsVersion,
)
from apps.deals.serializers import (
    DealActivitySerializer,
    DealCommentCreateSerializer,
    DealCommentSerializer,
    DealRequestCreateSerializer,
    DealRequestSerializer,
    DealSerializer,
    DealTaskCreateSerializer,
    DealTaskSerializer,
    DealTermsProposalSerializer,
    DealTermsSerializer,
    DealTransitionSerializer,
    DealPaymentSerializer,
    DisputeCancelSerializer,
    DisputeProposalInputSerializer,
    DisputeProposalSerializer,
    PaymentClaimSerializer,
    RejectReasonSerializer,
    TermsApprovalSerializer,
)
from apps.roles.permissions import IsBuyer, IsSellerLike


def _ip(request):
    return request.META.get("REMOTE_ADDR")


def _deal_or_404(request, pk) -> Deal:
    try:
        deal = Deal.objects.select_related("listing", "buyer", "seller").get(pk=pk)
    except Deal.DoesNotExist as exc:
        raise NotFoundError("Сделка не найдена.", code="deal_not_found") from exc
    if not can_read_deal(user=request.user, deal=deal):
        # 404 rather than 403, so the existence of other people's deals is not revealed.
        raise NotFoundError("Сделка не найдена.", code="deal_not_found")
    return deal


# ---------------------------------------------------------------- offers (deal requests)


class MyOffersView(generics.ListAPIView):
    """Buyer: offers I have sent."""

    serializer_class = DealRequestSerializer
    permission_classes = [IsBuyer]

    def get_queryset(self):
        return DealRequest.objects.filter(buyer=self.request.user).select_related("listing", "buyer")


class ReceivedOffersView(generics.ListAPIView):
    """Seller: offers received on one of my listings."""

    serializer_class = DealRequestSerializer
    permission_classes = [IsSellerLike]

    def get_queryset(self):
        return DealRequest.objects.filter(listing__publisher=self.request.user).select_related("listing", "buyer")


class ListingOfferCreateView(APIView):
    permission_classes = [IsBuyer]

    def post(self, request, pk):
        serializer = DealRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = services.create_deal_request(
            listing_id=pk,
            buyer=request.user,
            proposed_price=serializer.validated_data["proposed_price"],
            message=serializer.validated_data["message"],
            ip=_ip(request),
        )
        return Response(DealRequestSerializer(req).data, status=status.HTTP_201_CREATED)


class OfferWithdrawView(APIView):
    permission_classes = [IsBuyer]

    def post(self, request, pk):
        req = _request_or_404(pk, buyer=request.user)
        req = services.withdraw_deal_request(request=req, buyer=request.user, ip=_ip(request))
        return Response(DealRequestSerializer(req).data)


class OfferAcceptView(APIView):
    permission_classes = [IsSellerLike]

    def post(self, request, pk):
        deal = services.accept_deal_request(request_id=pk, seller=request.user, ip=_ip(request))
        return Response(DealSerializer(deal).data, status=status.HTTP_201_CREATED)


class OfferRejectView(APIView):
    permission_classes = [IsSellerLike]

    def post(self, request, pk):
        RejectReasonSerializer(data=request.data).is_valid(raise_exception=True)
        req = _request_or_404(pk, seller=request.user)
        req = services.reject_deal_request(request=req, seller=request.user, ip=_ip(request))
        return Response(DealRequestSerializer(req).data)


def _request_or_404(pk, buyer=None, seller=None) -> DealRequest:
    qs = DealRequest.objects.select_related("listing", "buyer")
    if buyer is not None:
        qs = qs.filter(buyer=buyer)
    if seller is not None:
        qs = qs.filter(listing__publisher=seller)
    try:
        return qs.get(pk=pk)
    except DealRequest.DoesNotExist as exc:
        raise NotFoundError("Предложение не найдено.", code="offer_not_found") from exc


# ---------------------------------------------------------------- deals


class MyDealsView(generics.ListAPIView):
    """Deals where I am buyer, seller, or an assigned professional."""

    serializer_class = DealSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        return (
            Deal.objects.filter(
                Q(buyer=user) | Q(seller=user) | Q(participants__user=user)
                | Q(professional_assignments__professional__user=user,
                    professional_assignments__status="ACTIVE")
            )
            .select_related("listing", "buyer", "seller", "current_terms")
            .prefetch_related("participants__user")
            .distinct()
        )


class DealDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        deal = _deal_or_404(request, pk)
        return Response(DealSerializer(deal).data)


class DealTransitionView(APIView):
    """Named operation for a stage change. Generic PATCH on deal status is not supported."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        deal = _deal_or_404(request, pk)
        data = DealTransitionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        deal = services.transition_deal(
            deal=deal, actor=request.user, target=data.validated_data["status"],
            reason=data.validated_data["reason"], ip=_ip(request),
        )
        return Response(DealSerializer(deal).data)


class DealDisputeResumeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        deal = _deal_or_404(request, pk)
        deal = services.resume_disputed_deal(deal=deal, admin=request.user, ip=_ip(request))
        return Response(DealSerializer(deal).data)


class DealDisputeCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        deal = _deal_or_404(request, pk)
        data = DisputeCancelSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        deal = services.cancel_disputed_deal(deal=deal, admin=request.user, reason=data.validated_data["reason"],
                                             fault=data.validated_data["fault"], ip=_ip(request))
        return Response(DealSerializer(deal).data)


class DealCompletionConfirmView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        deal = _deal_or_404(request, pk)
        deal = services.confirm_completion(deal=deal, user=request.user, ip=_ip(request))
        return Response({
            "status": deal.status,
            "blockers": services.completion_blockers(deal),
            "deal": DealSerializer(deal).data,
        })


class DealCompletionStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        deal = _deal_or_404(request, pk)
        return Response({"blockers": services.completion_blockers(deal),
                         "stages": services.stage_progress(deal)})


class DealParticipantsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        from apps.deals.serializers import DealParticipantSerializer

        deal = _deal_or_404(request, pk)
        return Response(DealParticipantSerializer(deal.participants.select_related("user"), many=True).data)


class DealActivityView(generics.ListAPIView):
    serializer_class = DealActivitySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        deal = _deal_or_404(self.request, self.kwargs["pk"])
        return DealActivity.objects.filter(deal=deal).select_related("actor")


# ---------------------------------------------------------------- terms


class DealTermsListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        deal = _deal_or_404(request, pk)
        versions = deal.terms_versions.prefetch_related("approvals").all()
        return Response(DealTermsSerializer(versions, many=True).data)

    def post(self, request, pk):
        deal = _deal_or_404(request, pk)
        data = DealTermsProposalSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        version = services.propose_terms(deal=deal, user=request.user, fields=data.validated_data, ip=_ip(request))
        return Response(DealTermsSerializer(version).data, status=status.HTTP_201_CREATED)


class DealTermsApprovalView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, terms_pk):
        deal = _deal_or_404(request, pk)
        try:
            terms = DealTermsVersion.objects.get(pk=terms_pk, deal=deal)
        except DealTermsVersion.DoesNotExist as exc:
            raise NotFoundError("Версия условий не найдена.", code="terms_not_found") from exc
        data = TermsApprovalSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        terms = services.approve_terms(terms=terms, user=request.user, approved=data.validated_data["approved"],
                                       comment=data.validated_data["comment"], ip=_ip(request))
        return Response(DealTermsSerializer(terms).data)


# ---------------------------------------------------------------- tasks


class DealTaskListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        deal = _deal_or_404(request, pk)
        return Response(DealTaskSerializer(deal.tasks.all(), many=True).data)

    def post(self, request, pk):
        deal = _deal_or_404(request, pk)
        data = DealTaskCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        assignee = None
        if v["assigned_to"]:
            from apps.accounts.models import User

            assignee = User.objects.filter(pk=v["assigned_to"]).first()
            if assignee is None:
                raise NotFoundError("Исполнитель не найден.", code="assignee_not_found")
        task = services.create_task(deal=deal, actor=request.user, title=v["title"], stage=v["stage"],
                                    mandatory=v["mandatory"], assigned_to=assignee, due_date=v["due_date"])
        return Response(DealTaskSerializer(task).data, status=status.HTTP_201_CREATED)


class DealTaskCompleteView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, task_pk):
        deal = _deal_or_404(request, pk)
        try:
            task = DealTask.objects.get(pk=task_pk, deal=deal)
        except DealTask.DoesNotExist as exc:
            raise NotFoundError("Задача не найдена.", code="task_not_found") from exc
        task = services.complete_task(task=task, user=request.user, ip=_ip(request))
        return Response(DealTaskSerializer(task).data)


# ---------------------------------------------------------------- comments


class DealCommentView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        deal = _deal_or_404(request, pk)
        return Response(DealCommentSerializer(DealComment.objects.filter(deal=deal).select_related("author"), many=True).data)

    def post(self, request, pk):
        deal = _deal_or_404(request, pk)
        data = DealCommentCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        task = DealTask.objects.filter(pk=v["task"], deal=deal).first() if v["task"] else None
        terms = DealTermsVersion.objects.filter(pk=v["terms"], deal=deal).first() if v["terms"] else None
        from apps.documents.models import Document

        document = Document.objects.filter(pk=v["document"], deal=deal).first() if v["document"] else None
        comment = services.add_comment(deal=deal, author=request.user, body=v["body"], task=task, terms=terms,
                                       document=document)
        return Response(DealCommentSerializer(comment).data, status=status.HTTP_201_CREATED)


class DealPaymentListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        deal = _deal_or_404(request, pk)
        payments = deal.payments.select_related("payer", "payee", "receipt_document")
        return Response(DealPaymentSerializer(payments, many=True).data)


class DealPaymentClaimView(APIView):
    """The payer marks a payment as made and attaches a receipt from this deal's documents."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk, payment_pk):
        deal = _deal_or_404(request, pk)
        data = PaymentClaimSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        version = DocumentVersion.objects.select_related("document").filter(
            pk=data.validated_data["receipt_version_id"]).first()
        if version is None:
            raise NotFoundError("Квитанция не найдена.")
        receipt = version.document
        payment = services.claim_payment(deal=deal, payment_id=payment_pk, user=request.user,
                                         receipt_document=receipt, ip=_ip(request))
        return Response(DealPaymentSerializer(payment).data)


class DealPaymentConfirmView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, payment_pk):
        deal = _deal_or_404(request, pk)
        payment = services.confirm_payment(deal=deal, payment_id=payment_pk, user=request.user, ip=_ip(request))
        return Response(DealPaymentSerializer(payment).data)


class DisputeProposalView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        deal = _deal_or_404(request, pk)
        return Response(DisputeProposalSerializer(deal.dispute_proposals.select_related("user"), many=True).data)

    def post(self, request, pk):
        deal = _deal_or_404(request, pk)
        data = DisputeProposalInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        proposal = services.save_dispute_proposal(deal=deal, user=request.user,
                                                  fault=data.validated_data["fault"],
                                                  comment=data.validated_data["comment"])
        return Response(DisputeProposalSerializer(proposal).data, status=status.HTTP_201_CREATED)
