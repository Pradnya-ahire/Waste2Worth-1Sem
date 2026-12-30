from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from ..decorators import role_required
from ..models import (
    ApprovalStatus, AssignmentStatus, AvailabilityStatus, CollectorAssignment, Payment, PaymentStatus, RequestItem,
    RequestStatus, RequestStatusLog, Role,
)
from .. import services
from . import shared
from .common import month_bounds, render_app, request_qs, search_requests

OPEN = [RequestStatus.APPROVED, RequestStatus.ON_THE_WAY, RequestStatus.COLLECTED]


def _me(request):
    return request.user.collector


def _hub_of(collector):
    assoc = collector.associations.filter(association_status=ApprovalStatus.APPROVED).select_related("hub").first()
    return assoc.hub if assoc else None


def _mine_open(request):
    return request_qs().filter(assignments__collector=_me(request), assignments__assignment_status=AssignmentStatus.ACTIVE,
                               request_status__in=OPEN).order_by("preferred_datetime").distinct()


@role_required(Role.SCRAP_COLLECTOR)
def dashboard(request):
    me = _me(request)
    open_reqs = list(_mine_open(request))
    t = timezone.localdate()
    month = month_bounds(t.year, t.month)[0]
    mine_done = request_qs().filter(assignments__collector=me, request_status__in=[RequestStatus.SUBMITTED_TO_HUB, RequestStatus.COMPLETED],
                                    assignments__assigned_at__gte=month).distinct()
    kg = sum((r.actual_total or 0) for r in mine_done)
    pay = Payment.objects.filter(paid_by_collector=me, payment_status=PaymentStatus.PAYMENT_COMPLETED, paid_at__gte=month)
    return render_app(request, "collector/dashboard.html", "dashboard", me=me, hub=_hub_of(me), first_name=request.user.full_name.split()[0],
                      pending_count=len(open_reqs), nxt=open_reqs[0] if open_reqs else None, kg=kg, done_count=mine_done.count(),
                      cash=pay.aggregate(s=Sum("amount"))["s"] or 0, pay_count=pay.count())


@role_required(Role.SCRAP_COLLECTOR)
def pickups(request):
    return render_app(request, "collector/pickups.html", "pickups", rows=list(_mine_open(request)))


@role_required(Role.SCRAP_COLLECTOR)
def history(request):
    q = request.GET.get("q", "")
    qs = request_qs().filter(assignments__collector=_me(request), request_status__in=[RequestStatus.SUBMITTED_TO_HUB, RequestStatus.COMPLETED]).distinct()
    return render_app(request, "collector/history.html", "history", rows=search_requests(qs, q), q=q)


@role_required(Role.SCRAP_COLLECTOR)
def pickup_detail(request, pk):
    return shared.request_detail(request, pk, "collector_pickups", "Assigned pickups", "pickups")


@role_required(Role.SCRAP_COLLECTOR)
@require_POST
def toggle_availability(request):
    me = _me(request)
    me.availability_status = AvailabilityStatus.UNAVAILABLE if me.is_available else AvailabilityStatus.AVAILABLE
    me.save(update_fields=["availability_status"])
    hub = _hub_of(me)
    msg = f"You are now {me.get_availability_status_display()}."
    if me.is_available and hub:
        n = services.assign_pending(hub)
        if n:
            msg += f" {n} waiting pickup(s) were assigned using Round-Robin."
    messages.success(request, msg)
    return redirect(request.POST.get("next") or "collector_dashboard")


def _my_active(request, pk, status):
    req = get_object_or_404(request_qs(), pk=pk)
    a = req.active_assignment
    if a is None or a.collector_id != request.user.pk:
        messages.error(request, "This pickup is not assigned to you.")
        return None
    if req.request_status != status:
        messages.error(request, "This pickup is not in the right step for that action.")
        return None
    return req


@role_required(Role.SCRAP_COLLECTOR)
@require_POST
def on_the_way(request, pk):
    req = _my_active(request, pk, RequestStatus.APPROVED)
    if req:
        services.set_status(req, RequestStatus.ON_THE_WAY, "Collector is on the way")
        messages.success(request, "Status updated: On the way. The customer can now see it.")
    return redirect("collector_pickup_detail", pk=pk)


@role_required(Role.SCRAP_COLLECTOR)
@require_POST
def collected(request, pk):
    req = _my_active(request, pk, RequestStatus.ON_THE_WAY)
    if req:
        services.set_status(req, RequestStatus.COLLECTED, "Scrap collected from customer")
        messages.success(request, "Status updated: Collected. Now enter the actual weight.")
    return redirect("collector_pickup_detail", pk=pk)


@role_required(Role.SCRAP_COLLECTOR)
@require_POST
def mark_done(request, pk):
    """Step 1: the 'Payment completed' (Sell) or 'Done' (Donation) button.
    Records the weights and the cash payment. This finishes the customer's request."""
    req = _my_active(request, pk, RequestStatus.COLLECTED)
    if req is None:
        return redirect("collector_pickup_detail", pk=pk)
    if req.collection_settled:
        messages.info(request, "This is already done. You can now submit it to the hub.")
        return redirect("collector_pickup_detail", pk=pk)
    weights = {}
    for item in req.items.select_related("material"):
        try:
            w = Decimal(request.POST.get(f"weight_{item.pk}", "").strip())
            if not w.is_finite() or w <= 0 or w > 100000:
                raise InvalidOperation
        except InvalidOperation:
            messages.error(request, f"Enter the actual weight (kg) for {item.material.material_name}.")
            return redirect("collector_pickup_detail", pk=pk)
        weights[item.pk] = w
    total = services.record_collection(req, weights, request.user.collector, cash_paid=req.is_sell)
    remark = f"Weights recorded; cash payment of ₹{total:,.2f} completed" if req.is_sell else "Weights recorded (donation — no payment)"
    RequestStatusLog.objects.create(request=req, old_status=RequestStatus.COLLECTED, new_status=RequestStatus.COLLECTED, remarks=remark)
    messages.success(request, ("Payment completed. " if req.is_sell else "Done. ") + "The customer's request is finished. Now submit the scrap to the hub.")
    return redirect("collector_pickup_detail", pk=pk)


@role_required(Role.SCRAP_COLLECTOR)
@require_POST
def submit_to_hub(request, pk):
    """Step 2: hand the scrap over to the hub. Only the collector and the hub see this step."""
    req = _my_active(request, pk, RequestStatus.COLLECTED)
    if req is None:
        return redirect("collector_pickup_detail", pk=pk)
    if not req.collection_settled:
        messages.error(request, "Tap Payment completed first." if req.is_sell else "Enter the weights and tap Done first.")
        return redirect("collector_pickup_detail", pk=pk)
    services.set_status(req, RequestStatus.SUBMITTED_TO_HUB, "Submitted to the hub for verification")
    messages.success(request, "Scrap submitted to the hub. The hub will verify and complete the request.")
    return redirect("collector_pickups")
