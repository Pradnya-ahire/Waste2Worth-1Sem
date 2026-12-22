"""Helpers shared by every role's views."""
from datetime import date, datetime, time

from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from ..models import AssignmentStatus, PickupRequest, RequestStatus, Role

NAV = {
    Role.CUSTOMER: [
        ("dashboard", "Dashboard", "layout-dashboard", "customer_dashboard"),
        ("rates", "Market rates", "chart-column", "customer_rates"),
        ("new", "New request", "plus", "customer_new_request"),
        ("requests", "My requests", "recycle", "customer_requests"),
    ],
    Role.SCRAP_COLLECTOR: [
        ("dashboard", "Dashboard", "layout-dashboard", "collector_dashboard"),
        ("pickups", "Assigned pickups", "route", "collector_pickups"),
        ("history", "History", "clock-3", "collector_history"),
    ],
    Role.COLLECTION_HUB: [
        ("dashboard", "Dashboard", "layout-dashboard", "hub_dashboard"),
        ("requests", "Requests", "clipboard-check", "hub_requests"),
        ("collectors", "Collectors", "users", "hub_collectors"),
        ("assignments", "Assignments", "route", "hub_assignments"),
        ("verify", "Verify & complete", "package-check", "hub_verify"),
        ("inventory", "Inventory", "box", "hub_inventory"),
    ],
    Role.ADMIN: [
        ("dashboard", "Dashboard", "layout-dashboard", "admin_dashboard"),
        ("hubs", "Hub requests", "building-2", "admin_hubs"),
        ("users", "Users", "users", "admin_users"),
        ("materials", "Materials & rates", "indian-rupee", "admin_materials"),
        ("requests", "All requests", "recycle", "admin_requests"),
    ],
}

ROLE_LABEL = {
    Role.CUSTOMER: "Customer", Role.SCRAP_COLLECTOR: "Collector", Role.COLLECTION_HUB: "Hub Manager", Role.ADMIN: "Admin",
}

IN_PROGRESS = [RequestStatus.APPROVED, RequestStatus.ON_THE_WAY, RequestStatus.COLLECTED, RequestStatus.SUBMITTED_TO_HUB]


def month_bounds(year, month):
    """[start, end) aware datetimes of a month - avoids MySQL timezone-table lookups (__year/__date)."""
    start = timezone.make_aware(datetime(year, month, 1))
    end = timezone.make_aware(datetime(year + (month == 12), month % 12 + 1, 1))
    return start, end


def render_app(request, template, active, **ctx):
    role = request.user.role
    ctx.update(nav_items=NAV[role], active=active, role_label=ROLE_LABEL[role])
    return render(request, template, ctx)


def parse_request_query(q):
    """'W2W-1044' / '1044' -> request id, else None."""
    q = (q or "").strip().upper().replace("W2W-", "")
    return int(q) - 1000 if q.isdigit() and int(q) > 1000 else None


def request_qs():
    return PickupRequest.objects.select_related("customer__user", "hub").prefetch_related("items__material")


def status_filter(qs, status):
    if status and status in RequestStatus.values:
        qs = qs.filter(request_status=status)
    return qs


def search_requests(qs, q):
    q = (q or "").strip()
    if not q:
        return qs
    rid = parse_request_query(q)
    from django.db.models import Q
    cond = Q(customer__user__full_name__icontains=q)
    if rid:
        cond |= Q(request_id=rid)
    return qs.filter(cond)


def fmt_dt(dt):
    return timezone.localtime(dt).strftime("%d %b, %I:%M %p").lstrip("0") if dt else ""


def post_only_redirect(request, name, *args):
    return redirect(name, *args)


def money_post(value):
    """Parse a positive decimal from form input, else None."""
    from decimal import Decimal, InvalidOperation
    try:
        d = Decimal(str(value).strip())
    except (InvalidOperation, AttributeError):
        return None
    return d if d.is_finite() else None
