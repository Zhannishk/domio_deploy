"""Who may see or act inside a deal. Every deal-scoped check goes through here."""

from apps.deals.models import Deal


class DealAccess:
    BUYER = "BUYER"
    SELLER = "SELLER"
    PROFESSIONAL = "PROFESSIONAL"


def deal_access_for(*, user, deal: Deal) -> str | None:
    """Return the caller's role in this deal, or None.

    An active professional assignment is checked last so that a revoked assignment grants nothing.
    Admins are not returned here; use `user.is_admin_user` where admin read access is intended.
    """
    if user is None or not user.is_authenticated:
        return None
    if deal.buyer_id == user.pk:
        return DealAccess.BUYER
    if deal.seller_id == user.pk:
        return DealAccess.SELLER

    from apps.professionals.models import AssignmentStatus, ProfessionalAssignment

    if ProfessionalAssignment.objects.filter(
        deal=deal,
        status=AssignmentStatus.ACTIVE,
        professional__user=user,
    ).exists():
        return DealAccess.PROFESSIONAL
    return None


def can_read_deal(*, user, deal: Deal) -> bool:
    return bool(user.is_admin_user or deal_access_for(user=user, deal=deal))
