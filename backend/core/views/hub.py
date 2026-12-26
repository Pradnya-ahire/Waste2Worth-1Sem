from django.contrib import messages
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from ..decorators import role_required
from ..models import (
    AccountStatus, ApprovalStatus, AssignmentStatus, AvailabilityStatus, CollectorAssignment, HubCollector, HubInventory,
    RequestStatus, RequestStatusLog, Role, ScrapCollector, ScrapMaterial,
)
from .. import services
from . import shared
from .common import IN_PROGRESS, month_bounds, render_app, request_qs, search_requests

REJECT_REASONS = ["Outside service area", "Capacity unavailable", "Invalid details", "Other"]


def _hub(request):
    return request.user.hub


def _my_request(request, pk):
    return get_object_or_404(request_qs(), pk=pk, hub=_hub(request))


@role_required(Role.COLLECTION_HUB)
def dashboard(request):
    hub = _hub(request)
    reqs = hub.requests.all()
    today = timezone.localdate()
    todays = [r for r in reqs.exclude(request_status=RequestStatus.REJECTED) if timezone.localtime(r.preferred_datetime).date() == today]
    done_today = sum(1 for r in todays if r.request_status == RequestStatus.COMPLETED)
    pool = services.approved_collectors(hub)
    counts = {s: reqs.filter(request_status=s).count() for s in RequestStatus.values}
    bars = [("Requested", counts["REQUESTED"]), ("Approved", counts["APPROVED"]), ("On the way", counts["ON_THE_WAY"]),
            ("Collected", counts["COLLECTED"] + counts["SUBMITTED_TO_HUB"])]
    mx = max([b[1] for b in bars] + [1])
    bars = [(l, n, int(n / mx * 100)) for l, n in bars]
    inv = HubInventory.objects.filter(hub=hub).aggregate(s=Sum("quantity"))["s"] or 0
    unassigned = sum(1 for r in reqs.filter(request_status=RequestStatus.APPROVED) if r.active_assignment is None)
    return render_app(request, "hub/dashboard.html", "dashboard", hub=hub, pending=counts["REQUESTED"], todays=len(todays), done_today=done_today,
        avail=services.available_collectors(hub).count(), total_collectors=pool.count(), inventory=inv, bars=bars,
        pending_collectors=HubCollector.objects.filter(hub=hub, association_status=ApprovalStatus.PENDING).count(),
        to_verify=counts["SUBMITTED_TO_HUB"], unassigned=unassigned)


TABS = [
    ("pending", "Pending", [RequestStatus.REQUESTED]),
    ("approved", "Approved", IN_PROGRESS),
    ("rejected", "Rejected", [RequestStatus.REJECTED]),
    ("completed", "Completed", [RequestStatus.COMPLETED]),
]


@role_required(Role.COLLECTION_HUB)
def requests_list(request):
    hub = _hub(request)
    tab = request.GET.get("tab", "pending")
    if tab not in [t[0] for t in TABS]:
        tab = "pending"
    q = request.GET.get("q", "")
    base = request_qs().filter(hub=hub)
    tabs = [{"key": k, "label": l, "count": base.filter(request_status__in=s).count()} for k, l, s in TABS]
    statuses = next(s for k, _, s in TABS if k == tab)
    rows = search_requests(base.filter(request_status__in=statuses), q)
    return render_app(request, "hub/requests.html", "requests", tabs=tabs, tab=tab, rows=rows, q=q)


@role_required(Role.COLLECTION_HUB)
def request_detail(request, pk):
    return shared.request_detail(request, pk, "hub_requests", "All requests", "requests")


@role_required(Role.COLLECTION_HUB)
@require_POST
def approve_request(request, pk):
    req = _my_request(request, pk)
    if req.request_status != RequestStatus.REQUESTED:
        messages.error(request, "Only pending requests can be approved.")
        return redirect("hub_requests")
    services.set_status(req, RequestStatus.APPROVED, "Approved by hub")
    assignment = services.assign_request(req)
    if assignment:
        messages.success(request, f"{req.display_id} approved and assigned to {assignment.collector.user.full_name} (Round-Robin).")
    else:
        messages.warning(request, f"{req.display_id} approved, but no collector is available right now. Assign it from the Assignments page.")
    return redirect(request.POST.get("next") or "hub_requests")


@role_required(Role.COLLECTION_HUB)
@require_POST
def reject_request(request, pk):
    req = _my_request(request, pk)
    if req.request_status != RequestStatus.REQUESTED:
        messages.error(request, "Only pending requests can be rejected.")
        return redirect("hub_requests")
    reason = request.POST.get("reason") or "Rejected by hub"
    note = (request.POST.get("note") or "").strip()
    services.set_status(req, RequestStatus.REJECTED, f"{reason}" + (f" — {note}" if note else ""))
    messages.success(request, f"{req.display_id} rejected.")
    return redirect(request.POST.get("next") or "hub_requests")


@role_required(Role.COLLECTION_HUB)
def collectors(request):
    hub = _hub(request)
    pending = HubCollector.objects.filter(hub=hub, association_status=ApprovalStatus.PENDING).select_related("collector__user").order_by("requested_at")
    t = timezone.localdate()
    month = month_bounds(t.year, t.month)[0]
    team = []
    for c in services.approved_collectors(hub):
        c.pickups_month = CollectorAssignment.objects.filter(collector=c, request__hub=hub, assigned_at__gte=month).count()
        c.active_now = CollectorAssignment.objects.filter(collector=c, assignment_status=AssignmentStatus.ACTIVE,
                                                          request__request_status__in=[RequestStatus.APPROVED, RequestStatus.ON_THE_WAY, RequestStatus.COLLECTED]).count()
        team.append(c)
    return render_app(request, "hub/collectors.html", "collectors", team=team, pending=pending)


@role_required(Role.COLLECTION_HUB)
@require_POST
def respond_collector(request, assoc_id):
    assoc = get_object_or_404(HubCollector, pk=assoc_id, hub=_hub(request), association_status=ApprovalStatus.PENDING)
    approve = request.POST.get("decision") == "approve"
    assoc.association_status = ApprovalStatus.APPROVED if approve else ApprovalStatus.REJECTED
    assoc.responded_at = timezone.now()
    assoc.save()
    user = assoc.collector.user
    user.account_status = AccountStatus.APPROVED if approve else AccountStatus.REJECTED
    user.save(update_fields=["account_status"])
    messages.success(request, f"{user.full_name} {'approved' if approve else 'rejected'}.")
    if approve:
        services.assign_pending(_hub(request))
    return redirect("hub_collectors")


@role_required(Role.COLLECTION_HUB)
@require_POST
def toggle_availability(request, user_id):
    hub = _hub(request)
    collector = get_object_or_404(services.approved_collectors(hub), pk=user_id)
    collector.availability_status = (AvailabilityStatus.UNAVAILABLE if collector.is_available else AvailabilityStatus.AVAILABLE)
    collector.save(update_fields=["availability_status"])
    msg = f"{collector.user.full_name} marked {collector.get_availability_status_display()}."
    if collector.is_available:
        n = services.assign_pending(hub)
        if n:
            msg += f" {n} waiting request(s) assigned."
    messages.success(request, msg)
    return redirect(request.POST.get("next") or "hub_collectors")


@role_required(Role.COLLECTION_HUB)
def assignments(request):
    hub = _hub(request)
    queue = services.round_robin_queue(hub)
    nxt, rest = (queue[0], queue[1:]) if queue else (None, [])
    for c in ([nxt] + rest if nxt else []):
        c.active_now = CollectorAssignment.objects.filter(collector=c, assignment_status=AssignmentStatus.ACTIVE,
                       request__request_status__in=[RequestStatus.APPROVED, RequestStatus.ON_THE_WAY, RequestStatus.COLLECTED]).count()
    unavailable = [c for c in services.approved_collectors(hub) if not c.is_available]
    approved = list(request_qs().filter(hub=hub, request_status__in=[RequestStatus.APPROVED, RequestStatus.ON_THE_WAY, RequestStatus.COLLECTED]))
    waiting = [r for r in approved if r.active_assignment is None]
    current = [r for r in approved if r.active_assignment is not None]
    return render_app(request, "hub/assignments.html", "assignments", nxt=nxt, rest=rest, unavailable=unavailable, waiting=waiting,
                      current=current, collectors=services.available_collectors(hub))


@role_required(Role.COLLECTION_HUB)
@require_POST
def assign_now(request, pk=None):
    hub = _hub(request)
    if pk is None:
        n = services.assign_pending(hub)
        messages.success(request, f"{n} request(s) assigned using Round-Robin." if n else "No collector is available or nothing is waiting.")
        return redirect("hub_assignments")
    req = _my_request(request, pk)
    if req.request_status == RequestStatus.APPROVED and req.active_assignment is None:
        a = services.assign_request(req)
        if a:
            messages.success(request, f"Assigned to {a.collector.user.full_name}.")
        else:
            messages.warning(request, "No collector is available right now.")
    return redirect(request.POST.get("next") or "hub_assignments")


@role_required(Role.COLLECTION_HUB)
@require_POST
def reassign(request, pk):
    hub = _hub(request)
    req = _my_request(request, pk)
    if req.request_status not in (RequestStatus.APPROVED, RequestStatus.ON_THE_WAY):
        messages.error(request, "Only requests that are not yet collected can be reassigned.")
        return redirect("hub_assignments")
    choice = request.POST.get("collector")
    collector = None
    if choice and choice != "auto":
        collector = services.available_collectors(hub).filter(pk=choice).first()
        if collector is None:
            messages.error(request, "Selected collector is not available.")
            return redirect(request.POST.get("next") or "hub_assignments")
    old = req.collector
    # Round-Robin must not hand the request straight back to an unavailable collector; pool only has available ones.
    a = services.assign_request(req, collector)
    if a is None:
        messages.error(request, "No collector is available to take this request.")
    else:
        if req.request_status == RequestStatus.ON_THE_WAY:
            services.set_status(req, RequestStatus.APPROVED, "Reassigned — waiting for the new collector")
        note = (request.POST.get("note") or "").strip()
        if note:
            RequestStatusLog.objects.create(request=req, old_status=req.request_status, new_status=req.request_status, remarks=f"Reassign note: {note}"[:255])
        messages.success(request, f"{req.display_id} reassigned to {a.collector.user.full_name}.")
    return redirect(request.POST.get("next") or "hub_assignments")


@role_required(Role.COLLECTION_HUB)
def verify(request):
    rows = request_qs().filter(hub=_hub(request), request_status=RequestStatus.SUBMITTED_TO_HUB).order_by("created_at")
    return render_app(request, "hub/verify.html", "verify", rows=rows)


@role_required(Role.COLLECTION_HUB)
@require_POST
def complete(request, pk):
    from decimal import Decimal, InvalidOperation
    req = _my_request(request, pk)
    if req.request_status != RequestStatus.SUBMITTED_TO_HUB:
        messages.error(request, "This request has not been submitted by the collector yet.")
        return redirect("hub_verify")
    weights = {}
    for item in req.items.all():
        try:
            w = Decimal(request.POST.get(f"weight_{item.pk}", "").strip())
            if not w.is_finite() or w <= 0:
                raise InvalidOperation
        except InvalidOperation:
            messages.error(request, f"Enter a valid verified weight for {item.material.material_name}.")
            return redirect(request.POST.get("next") or "hub_verify")
        weights[item.pk] = w
    if not request.POST.get("material_ok"):
        messages.error(request, "Please confirm that the material has been verified.")
        return redirect(request.POST.get("next") or "hub_verify")
    services.complete_request(req, weights)
    messages.success(request, f"{req.display_id} verified and completed. Inventory updated.")
    return redirect("hub_verify")


@role_required(Role.COLLECTION_HUB)
def inventory(request):
    hub = _hub(request)
    stock = {i.material_id: i for i in HubInventory.objects.filter(hub=hub)}
    rows = []
    for m in ScrapMaterial.objects.all():
        inv = stock.get(m.pk)
        rows.append({"material": m, "qty": inv.quantity if inv else 0, "updated": inv.last_updated if inv else None})
    mx = max([float(r["qty"]) for r in rows] + [1])
    for r in rows:
        r["pct"] = int(float(r["qty"]) / mx * 100)
    total = sum(float(r["qty"]) for r in rows)
    return render_app(request, "hub/inventory.html", "inventory", rows=rows, total=total, in_stock=sum(1 for r in rows if r["qty"] > 0),
                      completed=hub.requests.filter(request_status=RequestStatus.COMPLETED).count())
