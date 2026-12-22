from functools import wraps

from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect

from .models import AccountStatus, ApprovalStatus, Role

ROLE_HOME = {
    Role.CUSTOMER: "customer_dashboard",
    Role.SCRAP_COLLECTOR: "collector_dashboard",
    Role.COLLECTION_HUB: "hub_dashboard",
    Role.ADMIN: "admin_dashboard",
}


def role_required(role):
    """Only logged-in, approved/active users of the given role may enter."""
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            user = request.user
            if not user.is_authenticated:
                messages.error(request, "Please log in to continue.")
                return redirect("login")
            if user.role != role:
                messages.error(request, "You are not allowed to open that page.")
                return redirect(ROLE_HOME[user.role])
            if not user.can_login:
                logout(request)
                messages.error(request, "Your account is not active. Please contact the administrator.")
                return redirect("login")
            if role == Role.COLLECTION_HUB and user.hub.approval_status != ApprovalStatus.APPROVED:
                logout(request)
                messages.error(request, "Your hub is not approved yet.")
                return redirect("login")
            return view(request, *args, **kwargs)
        return wrapper
    return decorator
