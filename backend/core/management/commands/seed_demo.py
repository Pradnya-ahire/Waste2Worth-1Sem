"""Creates demo data so every module can be tried immediately:  python manage.py seed_demo"""
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from core import services
from core.models import (
    AccountStatus, AdminProfile, ApprovalStatus, CollectionHub, Customer, HubCollector, HubInventory, PickupRequest, RequestItem,
    RequestStatus, RequestStatusLog, Role, ScrapCollector, ScrapMaterial, User,
)

PASSWORD = "Demo@1234"
ADMIN_PASSWORD = "Admin@123"

MATERIALS = [
    ("Newspaper", "Old newspapers and magazines, clean and dry", 18, 15),
    ("Cardboard", "Corrugated boxes and cartons", 14, 12),
    ("Plastic", "Bottles, containers, hard plastic", 28, 23),
    ("Iron", "Iron and steel scrap", 38, 32),
    ("Aluminium", "Cans, utensils and aluminium sheets", 120, 105),
    ("Copper", "Wires and copper pieces", 640, 580),
]


def user(email, name, phone, role, status, password=PASSWORD):
    u, created = User.objects.get_or_create(email=email, defaults=dict(full_name=name, phone=phone, role=role, account_status=status))
    if created:
        u.set_password(password)
        u.save()
    return u


class Command(BaseCommand):
    help = "Load demo materials, rates, hubs, collectors, customers and sample requests."

    def handle(self, *args, **opts):
        if User.objects.filter(email="admin@waste2worth.in").exists():
            self.stdout.write("Demo data already present - nothing to do.")
            return
        # Admin
        admin = User.objects.create_superuser("admin@waste2worth.in", ADMIN_PASSWORD, full_name="Admin User", phone="9000000001")
        # Materials + rates
        mats = {}
        for name, desc, market, buying in MATERIALS:
            m = ScrapMaterial.objects.create(material_name=name, description=desc)
            services.set_material_rates(m, Decimal(market), Decimal(buying))
            mats[name] = m
        # Hubs
        hubs = {}
        for key, name, area, pin, email, status in [
            ("kothrud", "Kothrud Green Hub", "Kothrud", "411038", "kothrud@waste2worth.in", ApprovalStatus.APPROVED),
            ("baner", "Baner Eco Hub", "Baner", "411045", "baner@waste2worth.in", ApprovalStatus.APPROVED),
            ("hadapsar", "Hadapsar Hub", "Hadapsar", "411028", "hadapsar@waste2worth.in", ApprovalStatus.APPROVED),
            ("wakad", "GreenCircle Recyclers", "Wakad", "411057", "greencircle@waste2worth.in", ApprovalStatus.PENDING),
        ]:
            u = user(email, f"{name} Manager", "9000000010", Role.COLLECTION_HUB,
                     AccountStatus.APPROVED if status == ApprovalStatus.APPROVED else AccountStatus.PENDING)
            hubs[key] = CollectionHub.objects.create(
                user=u, hub_name=name, area=area, pin_code=pin, address=f"{area} Main Road, Pune",
                approval_status=status, approved_by_admin=admin.admin_profile if status == ApprovalStatus.APPROVED else None)
        # Collectors
        def collector(email, name, vehicle, hub, approved=True, available=True):
            u = user(email, name, "9000000020", Role.SCRAP_COLLECTOR, AccountStatus.APPROVED if approved else AccountStatus.PENDING)
            c = ScrapCollector.objects.create(user=u, vehicle_no=vehicle, availability_status="AVAILABLE" if available else "UNAVAILABLE")
            HubCollector.objects.create(collector=c, hub=hub, association_status=ApprovalStatus.APPROVED if approved else ApprovalStatus.PENDING,
                                        responded_at=timezone.now() if approved else None)
            return c
        collector("rohan@waste2worth.in", "Rohan Mehta", "MH 12 QP 4821", hubs["kothrud"])
        collector("sameer@waste2worth.in", "Sameer Khan", "MH 12 AJ 4811", hubs["kothrud"])
        collector("priya@waste2worth.in", "Priya Jagtap", "MH 12 QP 4832", hubs["kothrud"], available=False)
        collector("akash@waste2worth.in", "Akash More", "MH 12 AJ 4843", hubs["kothrud"], approved=False)
        collector("vikas@waste2worth.in", "Vikas Pawar", "MH 14 BX 1190", hubs["baner"])
        # Customers
        custs = {}
        for email, name, pin in [("rhea@waste2worth.in", "Rhea Kulkarni", "411038"), ("amit@waste2worth.in", "Amit Joshi", "411045"),
                                 ("neha@waste2worth.in", "Neha Patil", "411038")]:
            u = user(email, name, "9000000030", Role.CUSTOMER, AccountStatus.ACTIVE)
            custs[name] = Customer.objects.create(user=u, address="Flat 4B, Ideal Colony", city="Pune", pin_code=pin)

        now = timezone.now()

        def make(cust, hub, rtype, items, status, days_ago=0, pref_days=0):
            req = PickupRequest.objects.create(customer=custs[cust], hub=hubs[hub], request_type=rtype,
                                               preferred_datetime=(now + timedelta(days=pref_days)).replace(hour=10, minute=30),
                                               pickup_address=f"Flat 4B, Ideal Colony, {hubs[hub].area}, Pune {hubs[hub].pin_code}",
                                               created_at=now - timedelta(days=days_ago))
            for mat, qty in items:
                est = services.money(Decimal(qty) * services.buying_rate_for(mats[mat])) if rtype == "SELL" else None
                RequestItem.objects.create(request=req, material=mats[mat], approx_quantity=Decimal(qty), estimated_value=est)
            RequestStatusLog.objects.create(request=req, new_status="REQUESTED", remarks="Pickup request submitted", changed_at=req.created_at)
            order = ["APPROVED", "ON_THE_WAY", "COLLECTED", "SUBMITTED_TO_HUB", "COMPLETED"]
            if status == "REJECTED":
                services.set_status(req, RequestStatus.REJECTED, "Outside service area")
                return req
            if status == "REQUESTED":
                return req
            services.set_status(req, RequestStatus.APPROVED, "Approved by hub")
            services.assign_request(req)
            for s in order[1: order.index(status) + 1]:
                if s == "SUBMITTED_TO_HUB":
                    weights = {i.pk: i.approx_quantity for i in req.items.all()}
                    services.record_collection(req, weights, req.collector, True)
                if s == "COMPLETED":
                    services.complete_request(req, {i.pk: i.actual_weight for i in req.items.all()})
                else:
                    services.set_status(req, s, "")
            return req

        make("Rhea Kulkarni", "kothrud", "SELL", [("Newspaper", 8), ("Plastic", 2)], "COMPLETED", days_ago=6)
        make("Rhea Kulkarni", "kothrud", "DONATE", [("Cardboard", 6)], "COMPLETED", days_ago=4)
        make("Rhea Kulkarni", "kothrud", "SELL", [("Iron", 10)], "REQUESTED", pref_days=1)
        make("Neha Patil", "kothrud", "SELL", [("Cardboard", 6)], "ON_THE_WAY", days_ago=1)
        make("Neha Patil", "kothrud", "SELL", [("Aluminium", 3)], "SUBMITTED_TO_HUB", days_ago=1)
        make("Rhea Kulkarni", "kothrud", "SELL", [("Plastic", 5)], "REQUESTED", pref_days=2)
        make("Amit Joshi", "baner", "DONATE", [("Iron", 12)], "APPROVED", pref_days=1)
        make("Amit Joshi", "kothrud", "SELL", [("Copper", 2)], "REJECTED", days_ago=3)

        self.stdout.write(self.style.SUCCESS(
            "Demo data loaded.\n  Admin:     admin@waste2worth.in / %s\n  Hub:       kothrud@waste2worth.in / %s\n"
            "  Collector: rohan@waste2worth.in / %s\n  Customer:  rhea@waste2worth.in / %s" % (ADMIN_PASSWORD, PASSWORD, PASSWORD, PASSWORD)))
