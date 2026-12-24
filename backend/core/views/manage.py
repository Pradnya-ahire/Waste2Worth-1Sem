"""Administrator module (URLs under /manage/)."""
from datetime import date
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from ..decorators import role_required
from ..models import (
    AccountStatus, ApprovalStatus, CollectionHub, PickupRequest, RequestItem, RequestStatus, Role, ScrapMaterial, User,
)
from .. import services
from . import shared
from .common import IN_PROGRESS, month_bounds, render_app, request_qs, search_requests, status_filter


@role_required(Role.ADMIN)
def dashboard(request):
    today = timezone.localdate()
    counts = {s: PickupRequest.objects.filter(request_status=s).count() for s in RequestStatus.values}
    total = sum(counts.values())
    # last 6 months of completed weight
    months = []
    y, m = today.year, today.month
    for _ in range(6):
        months.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    months.reverse()
    vals = []
    for (yy, mm) in months:
        start, end = month_bounds(yy, mm)
        s = RequestItem.objects.filter(request__request_status=RequestStatus.COMPLETED, request__created_at__gte=start,
                                       request__created_at__lt=end).aggregate(s=Sum("actual_weight"))["s"] or 0
        vals.append(float(s))
    top = max(vals + [1])
    pts = [(int(i * 600 / 5), round(165 - v / top * 140, 1)) for i, v in enumerate(vals)]
    line = " ".join(f"{x},{y}" for x, y in pts)
    area = line + f" 600,180 0,180"
    labels = [date(yy, mm, 1).strftime("%b") for yy, mm in months]
    inprog = sum(counts[s] for s in IN_PROGRESS)
    pct = lambda n: round(n * 100 / total) if total else 0
    donut = [("Completed", counts["COMPLETED"], "#16a34a"), ("In progress", inprog, "#f59e0b"),
             ("Requested", counts["REQUESTED"], "#fcd34d"), ("Rejected", counts["REJECTED"], "#ef4444")]
    acc, stops = 0, []
    for _, n, color in donut:
        p = n * 100 / total if total else 0
        stops.append(f"{color} {acc:.2f}% {acc + p:.2f}%")
        acc += p
    gradient = "conic-gradient(" + ", ".join(stops) + ")" if total else "#e8f4eb"
    ymax = f"{top:,.0f}"
    return render_app(request, "manage/dashboard.html", "dashboard",
        customers=User.objects.filter(role=Role.CUSTOMER).count(),
        collectors=User.objects.filter(role=Role.SCRAP_COLLECTOR, account_status=AccountStatus.APPROVED).count(),
        hubs=CollectionHub.objects.filter(approval_status=ApprovalStatus.APPROVED).count(),
        pending_hubs=CollectionHub.objects.filter(approval_status=ApprovalStatus.PENDING).count(),
        total=total, recycled=RequestItem.objects.filter(request__request_status=RequestStatus.COMPLETED).aggregate(s=Sum("actual_weight"))["s"] or 0,
        line=line, area=area, labels=labels, ylabels=[f"{top*k/4:,.0f}" for k in (4, 3, 2, 1)],
        donut=[(l, n, pct(n), c) for l, n, c in donut], gradient=gradient)


@role_required(Role.ADMIN)
def hubs(request):
    pending = CollectionHub.objects.filter(approval_status=ApprovalStatus.PENDING).select_related("user").order_by("registered_at")
    others = CollectionHub.objects.exclude(approval_status=ApprovalStatus.PENDING).select_related("user").order_by("hub_name")
    return render_app(request, "manage/hubs.html", "hubs", pending=pending, others=others)


@role_required(Role.ADMIN)
@require_POST
def respond_hub(request, hub_id):
    hub = get_object_or_404(CollectionHub, pk=hub_id, approval_status=ApprovalStatus.PENDING)
    approve = request.POST.get("decision") == "approve"
    hub.approval_status = ApprovalStatus.APPROVED if approve else ApprovalStatus.REJECTED
    hub.approved_by_admin = request.user.admin_profile if approve else None
    hub.save()
    hub.user.account_status = AccountStatus.APPROVED if approve else AccountStatus.REJECTED
    hub.user.save(update_fields=["account_status"])
    messages.success(request, f"{hub.hub_name} {'approved' if approve else 'rejected'}.")
    return redirect("admin_hubs")


@role_required(Role.ADMIN)
def users(request):
    q, role = request.GET.get("q", "").strip(), request.GET.get("role", "")
    qs = User.objects.filter(role__in=[Role.CUSTOMER, Role.SCRAP_COLLECTOR]).order_by("-created_at")
    if role in (Role.CUSTOMER, Role.SCRAP_COLLECTOR):
        qs = qs.filter(role=role)
    if q:
        qs = qs.filter(Q(full_name__icontains=q) | Q(email__icontains=q) | Q(phone__icontains=q))
    return render_app(request, "manage/users.html", "users", rows=qs, q=q, role=role)


@role_required(Role.ADMIN)
@require_POST
def toggle_user(request, user_id):
    user = get_object_or_404(User, pk=user_id, role__in=[Role.CUSTOMER, Role.SCRAP_COLLECTOR])
    if user.account_status in (AccountStatus.ACTIVE, AccountStatus.APPROVED):
        user.account_status = AccountStatus.INACTIVE
        verb = "deactivated"
    elif user.account_status == AccountStatus.INACTIVE:
        user.account_status = AccountStatus.ACTIVE if user.role == Role.CUSTOMER else AccountStatus.APPROVED
        verb = "activated"
    else:
        messages.error(request, "This account is still awaiting approval.")
        return redirect("admin_users")
    user.save(update_fields=["account_status"])
    messages.success(request, f"{user.full_name} {verb}.")
    return redirect(request.POST.get("next") or "admin_users")


def _rates_from_post(request):
    def parse(name):
        try:
            d = Decimal(request.POST.get(name, "").strip())
            return d if d.is_finite() and 0 <= d < 10000000 else None
        except InvalidOperation:
            return None
    return parse("market_rate"), parse("buying_rate")


@role_required(Role.ADMIN)
def materials(request):
    mats = list(ScrapMaterial.objects.all())
    for m in mats:
        m.cur = m.rate
        m.in_use = m.request_items.exists()
    return render_app(request, "manage/materials.html", "materials", materials=mats)


@role_required(Role.ADMIN)
@require_POST
def material_save(request, pk=None):
    name = (request.POST.get("material_name") or "").strip()
    desc = (request.POST.get("description") or "").strip() or None
    market, buying = _rates_from_post(request)
    if not name or market is None or buying is None:
        messages.error(request, "Enter a material name and valid market and buying rates.")
        return redirect("admin_materials")
    dup = ScrapMaterial.objects.filter(material_name__iexact=name)
    if pk:
        dup = dup.exclude(pk=pk)
    if dup.exists():
        messages.error(request, f"A material named “{name}” already exists.")
        return redirect("admin_materials")
    if pk:
        m = get_object_or_404(ScrapMaterial, pk=pk)
        m.material_name, m.description = name, desc
        m.save()
        cur = m.rate
        if cur is None or cur.market_rate != market or cur.company_buying_rate != buying:
            services.set_material_rates(m, market, buying)
        messages.success(request, f"{name} updated.")
    else:
        m = ScrapMaterial.objects.create(material_name=name, description=desc)
        services.set_material_rates(m, market, buying)
        messages.success(request, f"{name} added with current rates.")
    return redirect("admin_materials")


@role_required(Role.ADMIN)
@require_POST
def material_delete(request, pk):
    m = get_object_or_404(ScrapMaterial, pk=pk)
    if m.request_items.exists():
        messages.error(request, f"{m.material_name} is used in existing requests and cannot be removed.")
    else:
        name = m.material_name
        m.delete()
        messages.success(request, f"{name} removed.")
    return redirect("admin_materials")


@role_required(Role.ADMIN)
def requests_list(request):
    q, status, hub = request.GET.get("q", ""), request.GET.get("status", ""), request.GET.get("hub", "")
    qs = request_qs()
    if hub.isdigit():
        qs = qs.filter(hub_id=int(hub))
    qs = status_filter(search_requests(qs, q), status)
    return render_app(request, "manage/requests.html", "requests", rows=qs, q=q, status=status, hub=hub,
                      hubs=CollectionHub.objects.filter(approval_status=ApprovalStatus.APPROVED), statuses=RequestStatus.choices)


@role_required(Role.ADMIN)
def request_detail(request, pk):
    return shared.request_detail(request, pk, "admin_requests", "All requests", "requests")
