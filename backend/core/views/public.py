from django.contrib import messages
from django.contrib.auth import login, logout
from django.db import transaction
from django.db.models import Sum
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from ..decorators import ROLE_HOME
from .common import month_bounds
from ..forms import LoginForm, REGISTER_FORMS
from ..models import (
    AccountStatus, ApprovalStatus, CollectionHub, Customer, HubCollector, RequestItem, RequestStatus, Role,
    ScrapCollector, ScrapMaterial, User,
)

AWAIT_TEXT = {
    Role.SCRAP_COLLECTOR: ("Hub approval", "Your collector account is awaiting approval from the hub you selected. You can log in as soon as the hub approves you."),
    Role.COLLECTION_HUB: ("Admin approval", "Your hub registration is awaiting admin approval. We’ll let you log in as soon as it’s approved, usually within 24 hours."),
}


def landing(request):
    now = timezone.localtime()
    start, end = month_bounds(now.year, now.month)
    kg = RequestItem.objects.filter(
        request__request_status=RequestStatus.COMPLETED, request__created_at__gte=start, request__created_at__lt=end,
    ).aggregate(s=Sum("actual_weight"))["s"] or 0
    materials = [m for m in ScrapMaterial.objects.all() if m.rate]
    latest = max((m.rate.effective_from for m in materials), default=None)
    return render(request, "landing.html", {
        "impact_kg": f"{float(kg):,.0f}", "trees": int(float(kg) / 67), "impact_pct": min(100, int(float(kg) / 170)),
        "rates": materials[:4], "material_count": max(len(materials) - 3, 0), "materials": materials[:3], "latest_rate_date": latest,
    })


def dashboard(request):
    if not request.user.is_authenticated:
        return redirect("login")
    return redirect(ROLE_HOME[request.user.role])


def login_view(request):
    if request.user.is_authenticated and request.user.can_login:
        return redirect("dashboard")
    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = User.objects.filter(email__iexact=form.cleaned_data["email"].strip()).first()
        if user is None or not user.check_password(form.cleaned_data["password"]):
            form.add_error(None, "Invalid email or password.")
        elif user.account_status == AccountStatus.PENDING:
            request.session["awaiting_role"] = user.role
            return redirect("awaiting")
        elif user.account_status == AccountStatus.REJECTED:
            form.add_error(None, "Your registration was rejected. Please contact the administrator or the hub.")
        elif user.account_status == AccountStatus.INACTIVE:
            form.add_error(None, "Your account has been deactivated by the administrator.")
        else:
            login(request, user)
            messages.success(request, f"Welcome back, {user.full_name.split()[0]}!")
            return redirect("dashboard")
    return render(request, "auth/login.html", {"form": form})


@require_POST
def logout_view(request):
    logout(request)
    messages.success(request, "You have been logged out.")
    return redirect("login")


def register_view(request):
    if request.user.is_authenticated and request.user.can_login:
        return redirect("dashboard")
    role = request.GET.get("role") or request.POST.get("role") or "customer"
    if role not in REGISTER_FORMS:
        role = "customer"
    form_class = REGISTER_FORMS[role]
    form = form_class(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        with transaction.atomic():
            common = dict(full_name=d["full_name"], phone=d["phone"])
            if role == "customer":
                user = User.objects.create_user(d["email"], d["password"], role=Role.CUSTOMER, account_status=AccountStatus.ACTIVE, **common)
                Customer.objects.create(user=user, address=d["address"], city=d["city"], pin_code=d["pin_code"])
            elif role == "collector":
                user = User.objects.create_user(d["email"], d["password"], role=Role.SCRAP_COLLECTOR, account_status=AccountStatus.PENDING, **common)
                collector = ScrapCollector.objects.create(user=user, vehicle_no=d["vehicle_no"])
                HubCollector.objects.create(collector=collector, hub=d["hub"])
            else:
                user = User.objects.create_user(d["email"], d["password"], role=Role.COLLECTION_HUB, account_status=AccountStatus.PENDING, **common)
                CollectionHub.objects.create(user=user, hub_name=d["hub_name"], area=d["area"], address=d["address"], pin_code=d["pin_code"])
        if role == "customer":
            login(request, user)
            messages.success(request, "Account created successfully. Welcome to Waste2Worth!")
            return redirect("dashboard")
        request.session["awaiting_role"] = user.role
        return redirect("awaiting")
    return render(request, "auth/register.html", {"form": form, "role": role})


def awaiting(request):
    role = request.session.get("awaiting_role", Role.COLLECTION_HUB)
    title, text = AWAIT_TEXT.get(role, AWAIT_TEXT[Role.COLLECTION_HUB])
    return render(request, "auth/awaiting.html", {"title": title, "text": text})
