from django.conf import settings

from .models import ApprovalStatus, HubCollector, PickupRequest, RequestStatus, Role


def site(request):
    ctx = {"DEMO_MODE": settings.DEMO_MODE}
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated and user.role == Role.COLLECTION_HUB and hasattr(user, "hub"):
        hub = user.hub
        ctx["nav_pending_requests"] = PickupRequest.objects.filter(hub=hub, request_status=RequestStatus.REQUESTED).count()
        ctx["nav_pending_collectors"] = HubCollector.objects.filter(hub=hub, association_status=ApprovalStatus.PENDING).count()
    return ctx
