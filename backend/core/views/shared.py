"""Request detail page (used by customer, hub, collector and admin)."""
from django.shortcuts import get_object_or_404, render

from ..models import PickupRequest, RequestStatus, Role
from ..services import available_collectors, buying_rate_for
from .common import ROLE_LABEL, NAV, request_qs

STAGES = [
    ("Requested", RequestStatus.REQUESTED), ("Approved by hub", RequestStatus.APPROVED), ("Collector assigned", "ASSIGNED"),
    ("On the way", RequestStatus.ON_THE_WAY), ("Collected", RequestStatus.COLLECTED),
    ("Submitted to hub", RequestStatus.SUBMITTED_TO_HUB), ("Completed", RequestStatus.COMPLETED),
]


def build_timeline(req):
    logs = list(req.status_logs.all())
    first = {}
    for log in logs:
        first.setdefault(log.new_status, log.changed_at)
    first_assign = req.assignments.order_by("assigned_at").first()
    if first_assign:
        first["ASSIGNED"] = first_assign.assigned_at
    stages = []
    if req.request_status == RequestStatus.REJECTED:
        stages.append({"title": "Requested", "time": first.get("REQUESTED"), "done": True, "sub": ""})
        rej = next((l for l in reversed(logs) if l.new_status == "REJECTED"), None)
        stages.append({"title": "Rejected by hub", "time": first.get("REJECTED"), "done": True, "sub": rej.remarks if rej else ""})
        return stages
    last = -1
    for i, (_, key) in enumerate(STAGES):
        if key in first:
            last = i
    for i, (title, key) in enumerate(STAGES):
        stages.append({"title": title, "time": first.get(key), "done": i <= last and key in first or i < last, "sub": ""})
    if req.collector:
        for s in stages:
            if s["title"] == "Collector assigned":
                s["sub"] = req.collector.user.full_name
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
    ctx = dict(
        req=req, items=items, timeline=build_timeline(req), logs=req.status_logs.all(), assignment=req.active_assignment,
        back_url=back_url, back_label=back_label, nav_items=NAV[role], active=active, role_label=ROLE_LABEL[role],
        payment=getattr(req, "payment", None) if hasattr(req, "payment") else None,
    )
    if role == Role.COLLECTION_HUB:
        ctx["collectors"] = available_collectors(req.hub)
    if role == Role.SCRAP_COLLECTOR:
        ctx["is_mine"] = bool(ctx["assignment"] and ctx["assignment"].collector_id == request.user.pk)
    return render(request, "shared/request_detail.html", ctx)
