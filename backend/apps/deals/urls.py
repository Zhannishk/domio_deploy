from django.urls import path

from apps.deals.views import (
    DealPaymentClaimView,
    DealPaymentConfirmView,
    DealPaymentListView,
    DisputeProposalView,
    DealActivityView,
    DealCommentView,
    DealCompletionConfirmView,
    DealCompletionStatusView,
    DealDetailView,
    DealDisputeCancelView,
    DealDisputeResumeView,
    DealParticipantsView,
    DealTaskCompleteView,
    DealTaskListView,
    DealTermsApprovalView,
    DealTermsListView,
    DealTransitionView,
    ListingOfferCreateView,
    MyDealsView,
    MyOffersView,
    OfferAcceptView,
    OfferRejectView,
    OfferWithdrawView,
    ReceivedOffersView,
)

urlpatterns = [
    # Offers (deal requests)
    path("offers/mine/", MyOffersView.as_view(), name="offers-mine"),
    path("offers/received/", ReceivedOffersView.as_view(), name="offers-received"),
    path("listings/<uuid:pk>/offers/", ListingOfferCreateView.as_view(), name="listing-offer-create"),
    path("offers/<uuid:pk>/withdraw/", OfferWithdrawView.as_view(), name="offer-withdraw"),
    path("offers/<uuid:pk>/accept/", OfferAcceptView.as_view(), name="offer-accept"),
    path("offers/<uuid:pk>/reject/", OfferRejectView.as_view(), name="offer-reject"),

    # Deals
    path("deals/", MyDealsView.as_view(), name="deals-list"),
    path("deals/<uuid:pk>/", DealDetailView.as_view(), name="deal-detail"),
    path("deals/<uuid:pk>/transition/", DealTransitionView.as_view(), name="deal-transition"),
    path("deals/<uuid:pk>/dispute/resume/", DealDisputeResumeView.as_view(), name="deal-dispute-resume"),
    path("deals/<uuid:pk>/dispute/cancel/", DealDisputeCancelView.as_view(), name="deal-dispute-cancel"),
    path("deals/<uuid:pk>/completion/", DealCompletionStatusView.as_view(), name="deal-completion-status"),
    path("deals/<uuid:pk>/completion/confirm/", DealCompletionConfirmView.as_view(), name="deal-completion-confirm"),
    path("deals/<uuid:pk>/payments/", DealPaymentListView.as_view(), name="deal-payments"),
    path("deals/<uuid:pk>/payments/<uuid:payment_pk>/claim/", DealPaymentClaimView.as_view(), name="deal-payment-claim"),
    path("deals/<uuid:pk>/payments/<uuid:payment_pk>/confirm/", DealPaymentConfirmView.as_view(), name="deal-payment-confirm"),
    path("deals/<uuid:pk>/dispute/proposal/", DisputeProposalView.as_view(), name="deal-dispute-proposal"),
    path("deals/<uuid:pk>/participants/", DealParticipantsView.as_view(), name="deal-participants"),
    path("deals/<uuid:pk>/activity/", DealActivityView.as_view(), name="deal-activity"),

    # Terms
    path("deals/<uuid:pk>/terms/", DealTermsListView.as_view(), name="deal-terms"),
    path("deals/<uuid:pk>/terms/<uuid:terms_pk>/approval/", DealTermsApprovalView.as_view(), name="deal-terms-approval"),

    # Tasks and comments
    path("deals/<uuid:pk>/tasks/", DealTaskListView.as_view(), name="deal-tasks"),
    path("deals/<uuid:pk>/tasks/<uuid:task_pk>/complete/", DealTaskCompleteView.as_view(), name="deal-task-complete"),
    path("deals/<uuid:pk>/comments/", DealCommentView.as_view(), name="deal-comments"),
]
