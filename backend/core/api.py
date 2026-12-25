"""Small read-only Django REST Framework API used by the front end (rate display + nearby hub search)."""
from django.db.models import Case, IntegerField, Q, Value, When
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import ApprovalStatus, CollectionHub, ScrapMaterial


@api_view(["GET"])
def rates(request):
    data = []
    for m in ScrapMaterial.objects.all():
        r = m.rate
        if r:
            data.append({"material_id": m.pk, "material": m.material_name, "market_rate": r.market_rate,
                         "company_buying_rate": r.company_buying_rate, "unit": "kg", "effective_from": r.effective_from})
    return Response(data)


@api_view(["GET"])
def hubs(request):
    """Nearby approved collection hubs by area name or PIN code (?q=411038 or ?q=Kothrud)."""
    q = (request.GET.get("q") or "").strip()
    qs = CollectionHub.objects.filter(approval_status=ApprovalStatus.APPROVED)
    if q:
        qs = qs.filter(Q(pin_code__startswith=q) | Q(area__icontains=q) | Q(hub_name__icontains=q) | Q(address__icontains=q))
        qs = qs.annotate(rank=Case(When(pin_code=q, then=Value(0)), When(area__iexact=q, then=Value(1)), default=Value(2), output_field=IntegerField())).order_by("rank", "hub_name")
    else:
        qs = qs.order_by("hub_name")
    return Response([{"hub_id": h.hub_id, "hub_name": h.hub_name, "area": h.area, "address": h.address, "pin_code": h.pin_code} for h in qs[:20]])
