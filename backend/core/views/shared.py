"""Request detail page (used by customer, hub, collector and admin)."""
from types import SimpleNamespace

from django.shortcuts import get_object_or_404, render

from ..models import PaymentStatus, PickupRequest, RequestStatus, Role
from ..services import available_collectors, buying_rate_for
from .common import ROLE_LABEL, NAV, request_qs

STAGES = [
    ("Requested", RequestStatus.REQUESTED), ("Approved by hub", RequestStatus.APPROVED), ("Collector assigned", "ASSIGNED"),
    ("On the way", RequestStatus.ON_THE_WAY), ("Collected", RequestStatus.COLLECTED),
    ("Payment completed", "PAYMENT"),
    ("Submitted to hub", RequestStatus.SUBMITTED_TO_HUB), ("Completed", RequestStatus.COMPLETED),
]


def build_timeline(req, for_customer=False):
    logs = list(req.status_logs.all())
    first = {}
    for log in logs:
        first.setdefault(log.new_status, log.changed_at)
    first_assign = req.assignments.order_by("assigned_at").first()
    if first_assign:
        first["ASSIGNED"] = first_assign.assigned_at
    # Payment step: only for Sell requests, and shown as done when the cash payment is recorded.
    payment = getattr(req, "payment", None)
    if payment and payment.payment_status == PaymentStatus.PAYMENT_COMPLETED:
        first["PAYMENT"] = payment.paid_at or first.get(RequestStatus.COLLECTED)
    steps = [s for s in STAGES if s[1] != "PAYMENT" or req.is_sell]
    if for_customer:
        # "Submitted to hub" is an internal step. For the customer it is all done once they are paid.
        steps = [s for s in steps if s[1] != RequestStatus.SUBMITTED_TO_HUB]
        if RequestStatus.SUBMITTED_TO_HUB in first:
            first.setdefault(RequestStatus.COMPLETED, first[RequestStatus.SUBMITTED_TO_HUB])
        if req.collection_settled and req.request_status != RequestStatus.REJECTED:
            first.setdefault(RequestStatus.COMPLETED, first.get("PAYMENT") or first.get(RequestStatus.COLLECTED))
    stages = []
    if req.request_status == RequestStatus.REJECTED:
        stages.append({"title": "Requested", "time": first.get("REQUESTED"), "done": True, "sub": ""})
        rej = next((l for l in reversed(logs) if l.new_status == "REJECTED"), None)
        stages.append({"title": "Rejected by hub", "time": first.get("REJECTED"), "done": True, "sub": rej.remarks if rej else ""})
        return stages
    last = -1
    for i, (_, key) in enumerate(steps):
        if key in first:
            last = i
    for i, (title, key) in enumerate(steps):
        stages.append({"title": title, "time": first.get(key), "done": i <= last and key in first or i < last, "sub": ""})
    if req.collector:
        for s in stages:
            if s["title"] == "Collector assigned":
                s["sub"] = req.collector.user.full_name
    for s in stages:
        if s["title"] == "Payment completed" and s["done"] and payment:
            s["sub"] = f"₹{payment.amount:,.2f} paid in cash"
    return stages


def can_view(user, req):
    if user.role == Role.ADMIN:
        return True
    if user.role == Role.CUSTOMER:
        return req.customer_id == user.pk
    if user.role == Role.COLLECTION_HUB:
        return req.hub_id == user.hub.hub_id
    if user.role == Role.SCRAP_COLLECTOR:
        return req.assignments.filter(collector_id=user.pk).exists()
    return False


def request_detail(request, pk, back_url, back_label, active):
    req = get_object_or_404(request_qs(), pk=pk)
    if not can_view(request.user, req):
        from django.http import Http404
        raise Http404
    role = request.user.role
    items = list(req.items.select_related("material").prefetch_related("photos"))
    for it in items:
        it.rate_now = buying_rate_for(it.material)
    customer = role == Role.CUSTOMER
    logs = req.status_logs.all()
    if customer:
        # The customer never sees the hub handover. The collector's payment entry is shown as "Payment completed".
        shown = []
        for l in logs:
            if l.new_status == RequestStatus.SUBMITTED_TO_HUB:
                continue
            if l.new_status == RequestStatus.COLLECTED and l.old_status == RequestStatus.COLLECTED:
                l = SimpleNamespace(new_status="PAYMENT_COMPLETED" if req.is_sell else "COMPLETED", old_status=None,
                                    remarks=l.remarks, changed_at=l.changed_at)
            shown.append(l)
        logs = shown
    ctx = dict(
        req=req, items=items, timeline=build_timeline(req, customer), logs=logs, assignment=req.active_assignment,
        shown_class=req.customer_status_class if customer else req.status_class,
        shown_text=req.customer_status_text if customer else req.status_text,
        back_url=back_url, back_label=back_label, nav_items=NAV[role], active=active, role_label=ROLE_LABEL[role],
        payment=getattr(req, "payment", None) if hasattr(req, "payment") else None,
    )
    if role == Role.COLLECTION_HUB:
        ctx["collectors"] = available_collectors(req.hub)
    if role == Role.SCRAP_COLLECTOR:
        ctx["is_mine"] = bool(ctx["assignment"] and ctx["assignment"].collector_id == request.user.pk)
    return render(request, "shared/request_detail.html", ctx)
