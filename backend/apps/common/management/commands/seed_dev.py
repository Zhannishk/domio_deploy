"""Realistic development data. Refuses to run when DEBUG is off. Never use in production.

Creates: an admin, a seller, a buyer, a realtor, a verified lawyer, and one verified apartment listing.
All passwords come from DEV_SEED_PASSWORD (default: a clearly local-only value).
"""

import os
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts.models import User
from apps.listings.models import Listing, ListingStatus, ModerationStatus, PublisherType, VerificationStatus
from apps.properties.models import (
    BuildingType,
    OwnershipStatus,
    Property,
    PropertyCondition,
    PropertyOwnership,
)
from apps.roles.models import RoleCode
from apps.roles.services import grant_role


class Command(BaseCommand):
    help = "Create local development data. Requires DEBUG=1."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_dev запрещён при DEBUG=0.")

        password = os.environ.get("DEV_SEED_PASSWORD", "DevPassword-2026!")
        users = {}
        for email, name, roles in [
            ("admin@domio.local", "Администратор DOMIO", [RoleCode.ADMIN]),
            ("seller@domio.local", "Айгерим Сейтжанова", [RoleCode.SELLER]),
            ("buyer@domio.local", "Данияр Ахметов", [RoleCode.BUYER]),
            ("realtor@domio.local", "Асель Нурланова", [RoleCode.REALTOR]),
            ("lawyer@domio.local", "Тимур Касымов", [RoleCode.LAWYER]),
        ]:
            user, created = User.objects.get_or_create(email=email, defaults={"full_name": name})
            if created:
                user.set_password(password)
                user.save()
            for code in roles:
                grant_role(user=user, code=code, granted_by=None)
            users[email] = user

        seller = users["seller@domio.local"]
        prop, _ = Property.objects.get_or_create(
            address="ул. Абая 150, кв. 42",
            defaults=dict(
                district="Бостандыкский район", rooms=3, total_area=Decimal("92.50"),
                living_area=Decimal("58.00"), kitchen_area=Decimal("14.20"), floor=7, total_floors=12,
                building_year=2009, building_type=BuildingType.MONOLITH, condition=PropertyCondition.GOOD,
                latitude=Decimal("43.236000"), longitude=Decimal("76.945000"),
            ),
        )
        PropertyOwnership.objects.get_or_create(
            property=prop, owner=seller,
            defaults={"share": 100, "status": OwnershipStatus.VERIFIED, "reviewed_at": timezone.now()},
        )

        listing, created = Listing.objects.get_or_create(
            property=prop,
            publisher=seller,
            defaults=dict(
                publisher_type=PublisherType.OWNER,
                contact_person="Айгерим",
                contact_phone="+7 700 000 00 00",
                price=Decimal("48500000.00"),
                currency="KZT",
                description="Светлая трёхкомнатная квартира с видом на горы. Окна ПВХ, новая сантехника, "
                            "мебель и техника остаются по договорённости.",
                status=ListingStatus.ACTIVE,
                verification_status=VerificationStatus.VERIFIED,
                moderation_status=ModerationStatus.APPROVED,
                published_at=timezone.now(),
                expires_at=timezone.now() + timedelta(days=60),
            ),
        )
        self.stdout.write(self.style.SUCCESS(
            f"Seed complete. Listing {'created' if created else 'exists'}: {listing.pk}. "
            f"Logins: admin@domio.local, seller@domio.local, buyer@domio.local, realtor@domio.local, "
            f"lawyer@domio.local — password from DEV_SEED_PASSWORD."
        ))
