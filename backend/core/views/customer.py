import json
from datetime import datetime, time, timedelta
from decimal import Decimal

from django import forms
from django.contrib import messages
from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import redirect
from django.utils import timezone

from ..decorators import role_required
from ..models import (
    ApprovalStatus, CollectionHub, PaymentStatus, PickupRequest, RequestItem, RequestPhoto, RequestStatus, RequestStatusLog,
    RequestType, Role, ScrapMaterial,
)
from ..services import buying_rate_for, money
from . import shared
from .common import IN_PROGRESS, render_app, request_qs, search_requests, status_filter

SLOTS = [(9, "9:00 AM – 11:00 AM"), (11, "11:00 AM – 1:00 PM"), (14, "2:00 PM – 4:00 PM"), (16, "4:00 PM – 6:00 PM")]


@role_required(Role.CUSTOMER)
def dashboard(request):
    cust = request.user.customer
    reqs = list(request_qs().filter(customer=cust))
    today = timezone.localdate()
    active = [r for r in reqs if r.customer_status not in (RequestStatus.COMPLETED, RequestStatus.REJECTED)]
    arriving = sum(1 for r in active if timezone.localtime(r.preferred_datetime).date() == today)
    done = [r for r in reqs if r.customer_status == RequestStatus.COMPLETED]
    recycled = sum((r.actual_total or 0) for r in done)
    month_kg = sum((r.actual_total or 0) for r in done if timezone.localtime(r.created_at).month == today.month and timezone.localtime(r.created_at).year == today.year)
    sell_done = [r for r in done if r.is_sell and r.final_total]
    earned = sum(r.final_total for r in sell_done)
    return render_app(request, "customer/dashboard.html", "dashboard",
        first_name=request.user.full_name.split()[0], active_count=len(active), arriving=arriving,
        recycled=recycled, month_kg=month_kg, earned=earned, pickups=len(sell_done), recent=reqs[:3], co2=float(recycled) * 1.5)


@role_required(Role.CUSTOMER)
def rates(request):
    mats = [m for m in ScrapMaterial.objects.all() if m.rate]
    latest = max((m.rate.effective_from for m in mats), default=None)
    return render_app(request, "customer/rates.html", "rates", materials=mats, latest=latest)


def _error_step(errors):
    if "items" in errors:
        return 2
    if "schedule" in errors:
        return 3
    return 1


@role_required(Role.CUSTOMER)
def new_request(request):
    cust = request.user.customer
    materials = [m for m in ScrapMaterial.objects.all() if m.rate]
    mat_json = {str(m.pk): {"name": m.material_name, "rate": float(m.rate.company_buying_rate)} for m in materials}
    initial = {"pin": cust.pin_code, "hub": "", "type": "SELL", "address": f"{cust.address}, {cust.city} {cust.pin_code}",
               "date": "", "slot": "", "items": []}
    start_step = 1

    if request.method == "POST":
        P = request.POST
        errors = {}
        hub = CollectionHub.objects.filter(hub_id=P.get("hub") or 0, approval_status=ApprovalStatus.APPROVED).first()
        rtype = P.get("request_type")
        address = (P.get("pickup_address") or "").strip()
        slot = P.get("slot")
        date_str = P.get("pickup_date")
        initial.update(pin=P.get("pin", ""), hub=P.get("hub", ""), type=rtype or "SELL", address=address, date=date_str or "", slot=slot or "")
        if hub is None:
            errors["hub"] = "Please select a collection hub."
        if rtype not in RequestType.values:
            errors["hub"] = "Choose Sell or Donate."
        # items
        items, item_errors, view_items = [], [], []
        for idx in P.getlist("idx"):
            mat = ScrapMaterial.objects.filter(pk=P.get(f"material_{idx}") or 0).first()
            raw_qty = P.get(f"quantity_{idx}")
            photo = request.FILES.get(f"photo_{idx}")
            view_items.append({"material": P.get(f"material_{idx}", ""), "qty": raw_qty or ""})
            try:
                qty = Decimal(str(raw_qty).strip())
                if not qty.is_finite() or qty <= 0 or qty > 100000:
                    raise ValueError
            except Exception:
                item_errors.append("Enter a valid approximate quantity (kg) for every item.")
                continue
            if mat is None or not mat.rate:
                item_errors.append("Select a valid scrap material for every item.")
                continue
            if photo is None:
                item_errors.append(f"Please upload a photo of the {mat.material_name} scrap.")
                continue
            try:
                forms.ImageField().clean(photo)
                if photo.size > 5 * 1024 * 1024:
                    raise forms.ValidationError("too big")
            except forms.ValidationError:
                item_errors.append(f"The photo for {mat.material_name} must be an image under 5 MB.")
                continue
            items.append((mat, qty, photo))
        initial["items"] = view_items
        if not P.getlist("idx"):
            item_errors.append("Add at least one scrap material.")
        if item_errors:
            errors["items"] = item_errors[0]
        # schedule
        preferred = None
        if not address:
            errors["schedule"] = "Please enter the pickup address."
        else:
            try:
                d = datetime.strptime(date_str, "%Y-%m-%d").date()
                hour = int(slot)
                if hour not in dict(SLOTS):
                    raise ValueError
                preferred = timezone.make_aware(datetime.combine(d, time(hour, 0)))
                if preferred.date() < timezone.localdate() or preferred + timedelta(hours=2) < timezone.now():
                    errors["schedule"] = "Please choose a future pickup date and time."
            except (ValueError, TypeError):
                errors["schedule"] = "Please choose a valid pickup date and time slot."
        if errors:
            for msg in errors.values():
                messages.error(request, msg)
            start_step = min(_error_step(errors), 3)
        else:
            with transaction.atomic():
                req = PickupRequest.objects.create(
                    customer=cust, hub=hub, request_type=rtype, preferred_datetime=preferred, pickup_address=address[:255],
                )
                for mat, qty, photo in items:
                    est = money(qty * buying_rate_for(mat)) if rtype == RequestType.SELL else None
                    item = RequestItem.objects.create(request=req, material=mat, approx_quantity=qty, estimated_value=est)
                    RequestPhoto.objects.create(request_item=item, photo_path=photo)
                RequestStatusLog.objects.create(request=req, old_status=None, new_status=RequestStatus.REQUESTED, remarks="Pickup request submitted")
            messages.success(request, f"Pickup request {req.display_id} created successfully.")
            return redirect("customer_request_detail", pk=req.pk)

    return render_app(request, "customer/new_request.html", "new", materials=materials, mat_json=mat_json, initial=initial,
                      slots=SLOTS, today=timezone.localdate().isoformat(),
                      wizard={"materials": mat_json, "initial": initial, "start_step": start_step})


@role_required(Role.CUSTOMER)
def my_requests(request):
    qs = request_qs().filter(customer=request.user.customer)
    q, status = request.GET.get("q", ""), request.GET.get("status", "")
    qs = search_requests(qs, q)
    # For the customer "Completed" also covers a paid request that is still on its way to the hub.
    settled = Q(payment__payment_status=PaymentStatus.PAYMENT_COMPLETED) | Q(request_type=RequestType.DONATE, items__actual_weight__isnull=False)
    if status == RequestStatus.COMPLETED:
        qs = qs.filter(Q(request_status__in=[RequestStatus.COMPLETED, RequestStatus.SUBMITTED_TO_HUB]) | (Q(request_status=RequestStatus.COLLECTED) & settled)).distinct()
    elif status == RequestStatus.COLLECTED:
        qs = qs.filter(request_status=RequestStatus.COLLECTED).exclude(pk__in=qs.filter(settled).values("pk"))
    else:
        qs = status_filter(qs, status)
    statuses = [c for c in RequestStatus.choices if c[0] != RequestStatus.SUBMITTED_TO_HUB]
    return render_app(request, "customer/requests.html", "requests", rows=qs, q=q, status=status, statuses=statuses)


@role_required(Role.CUSTOMER)
def request_detail(request, pk):
    return shared.request_detail(request, pk, "customer_requests", "All requests", "requests")
