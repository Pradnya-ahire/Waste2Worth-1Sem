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


from .services import approved_collectors, available_collectors, buying_rate_for, money, set_status


def _last_seq(hub):
    return CollectorAssignment.objects.filter(request__hub=hub).aggregate(m=Max("round_robin_seq"))["m"] or 0


def next_collector(hub):
    """Cyclic Round-Robin: the next available collector after the one assigned last."""
    pool = list(available_collectors(hub))
    if not pool:
        return None
    last = CollectorAssignment.objects.filter(request__hub=hub).order_by("-round_robin_seq", "-assignment_id").first()
    if last:
        for c in pool:
            if c.pk > last.collector_id:
                return c
    return pool[0]


def round_robin_queue(hub):
    """Available collectors in the order they will be served (next first)."""
    pool = list(available_collectors(hub))
    nxt = next_collector(hub)
    if not pool or nxt is None:
        return []
    i = pool.index(nxt)
    return pool[i:] + pool[:i]


@transaction.atomic
def assign_request(req, collector=None):
    """Assign (or reassign) a request. collector=None -> Round-Robin pick. Returns assignment or None."""
    if collector is None:
        collector = next_collector(req.hub)
        if collector is None:
            return None
    seq = _last_seq(req.hub) + 1
    req.assignments.filter(assignment_status=AssignmentStatus.ACTIVE).update(assignment_status=AssignmentStatus.REASSIGNED)
    assignment = CollectorAssignment.objects.create(request=req, collector=collector, round_robin_seq=seq)
    RequestStatusLog.objects.create(
        request=req, old_status=req.request_status, new_status=req.request_status,
        remarks=f"Assigned to collector {collector.user.full_name}",
    )
    return assignment


def assign_pending(hub):
    """Assign every approved-but-unassigned request of a hub (oldest first). Returns count."""
    count = 0
    pending = hub.requests.filter(request_status=RequestStatus.APPROVED).order_by("created_at")
    for req in pending:
        if req.active_assignment is None:
            if assign_request(req) is None:
                break
            count += 1
    return count


# ------------------------------------------------- collection / payment ----
@transaction.atomic
def record_collection(req, weights, collector, cash_paid):
    """weights: {item_id: Decimal}. Saves actual weights, final values and (for Sell) the cash payment."""
    total = Decimal("0")
    for item in req.items.select_related("material"):
        w = money(weights[item.pk])
        item.actual_weight = w
        if req.is_sell:
            rate = buying_rate_for(item.material)
            item.applied_buying_rate = rate
            item.final_value = money(w * rate)
            total += item.final_value
        item.save()
    if req.is_sell:
        Payment.objects.update_or_create(
            request=req,
            defaults=dict(
                paid_by_collector=collector, amount=money(total), payment_mode="CASH",
                payment_status=PaymentStatus.PAYMENT_COMPLETED if cash_paid else PaymentStatus.PENDING,
                paid_at=timezone.now() if cash_paid else None,
            ),
        )
    return money(total)


@transaction.atomic
def complete_request(req, verified_weights):
    """Hub verification: update inventory with verified weights and mark COMPLETED."""
    now = timezone.now()
    notes = []
    for item in req.items.select_related("material"):
        verified = money(verified_weights.get(item.pk, item.actual_weight))
        inv, _ = HubInventory.objects.get_or_create(hub=req.hub, material=item.material, defaults={"quantity": 0})
        inv.quantity = (inv.quantity or 0) + verified
        inv.last_updated = now
        inv.save()
        if item.actual_weight is not None and verified != item.actual_weight:
            notes.append(f"{item.material.material_name}: collector {item.actual_weight:g} kg, verified {verified:g} kg")
    req.assignments.filter(assignment_status=AssignmentStatus.ACTIVE).update(assignment_status=AssignmentStatus.COMPLETED)
    remark = "Material and weight verified; inventory updated"
    if notes:
        remark += " (" + "; ".join(notes) + ")"
    set_status(req, RequestStatus.COMPLETED, remark)
