"""Business logic: rates, status changes, Round-Robin assignment, inventory."""
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from .models import (
    AssignmentStatus, AvailabilityStatus, AccountStatus, ApprovalStatus, CollectorAssignment, HubCollector,
    HubInventory, MaterialRate, Payment, PaymentStatus, RequestStatus, RequestStatusLog, ScrapCollector, ScrapMaterial,
)

TWO = Decimal("0.01")


def money(value):
    return (Decimal(value)).quantize(TWO)


# ---------------------------------------------------------------- rates ----
def set_material_rates(material, market_rate, buying_rate):
    """Create a new effective rate row (keeps history, closes the previous row)."""
    today = timezone.localdate()
    current = material.rate
    if current and current.effective_from == today:
        current.market_rate, current.company_buying_rate = market_rate, buying_rate
        current.save()
        return current
    if current:
        current.effective_to = today - timedelta(days=1)
        current.save()
    return MaterialRate.objects.create(
        material=material, market_rate=market_rate, company_buying_rate=buying_rate, effective_from=today
    )


def buying_rate_for(material):
    rate = material.rate
    return rate.company_buying_rate if rate else Decimal("0")


# --------------------------------------------------------------- status ----
def set_status(req, new_status, remarks=""):
    old = req.request_status
    req.request_status = new_status
    req.save(update_fields=["request_status"])
    RequestStatusLog.objects.create(request=req, old_status=old, new_status=new_status, remarks=(remarks or "")[:255])


# ---------------------------------------------------------- round robin ----
def approved_collectors(hub):
    return ScrapCollector.objects.filter(
        associations__hub=hub, associations__association_status=ApprovalStatus.APPROVED,
        user__account_status=AccountStatus.APPROVED,
    ).select_related("user").distinct().order_by("user_id")


def available_collectors(hub):
    return approved_collectors(hub).filter(availability_status=AvailabilityStatus.AVAILABLE)


# Round-Robin assignment, collection and verification (Modules 3 and 4)
try:
    from .services_ops import *  # noqa: F401,F403
except ModuleNotFoundError as exc:
    if exc.name != f"{__package__}.services_ops":
        raise
