"""End-to-end flow test: python manage.py test"""
import importlib.util
import io
import unittest

from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .models import (
    CollectionHub, CollectorAssignment, HubInventory, Payment, PickupRequest, RequestStatus, ScrapMaterial, User,
)


# These full-flow tests use all 5 modules, so they run only after both branches are merged.
ALL_MODULES = all(importlib.util.find_spec(f"core.routes.m{i}") for i in range(1, 6))
needs_all_modules = unittest.skipUnless(ALL_MODULES, "needs all 5 modules (merge both branches first)")


def photo(name="s.jpg"):
    buf = io.BytesIO()
    Image.new("RGB", (20, 20), "green").save(buf, "JPEG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


@needs_all_modules
@override_settings(MEDIA_ROOT="/tmp/w2w_test_media")
class FullFlow(TestCase):
    def setUp(self):
        call_command("seed_demo", verbosity=0)

    def login(self, email, pw="Demo@1234"):
        self.client.logout()
        r = self.client.post(reverse("login"), {"email": email, "password": pw})
        self.assertEqual(r.status_code, 302, r.content[:300])

    def test_public_pages(self):
        for name in ("landing", "login", "register"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)
        for role in ("customer", "collector", "hub"):
            self.assertEqual(self.client.get(reverse("register") + f"?role={role}").status_code, 200)
        self.assertEqual(self.client.get("/api/hubs/?q=411038").json()[0]["hub_name"], "Kothrud Green Hub")
        self.assertTrue(self.client.get("/api/rates/").json())

    def test_registration_and_approvals(self):
        # hub registers -> pending -> cannot see dashboard -> admin approves
        r = self.client.post(reverse("register"), {"role": "hub", "full_name": "New Hub", "phone": "9876543210", "email": "newhub@x.in",
            "password": "Password1", "hub_name": "Hinjewadi Hub", "area": "Hinjewadi", "address": "Phase 1", "pin_code": "411057"})
        self.assertRedirects(r, reverse("awaiting"))
        r = self.client.post(reverse("login"), {"email": "newhub@x.in", "password": "Password1"})
        self.assertRedirects(r, reverse("awaiting"))
        self.login("admin@waste2worth.in", "Admin@123")
        hub = CollectionHub.objects.get(hub_name="Hinjewadi Hub")
        self.client.post(reverse("admin_respond_hub", args=[hub.pk]), {"decision": "approve"})
        self.login("newhub@x.in", "Password1")
        self.assertEqual(self.client.get(reverse("hub_dashboard")).status_code, 200)
        # collector registers to that hub -> hub approves
        self.client.logout()
        h = CollectionHub.objects.get(hub_name="Hinjewadi Hub")
        r = self.client.post(reverse("register"), {"role": "collector", "full_name": "Col One", "phone": "9876543211", "email": "col1@x.in",
            "password": "Password1", "vehicle_no": "MH 12 ZZ 9999", "hub": h.pk})
        self.assertRedirects(r, reverse("awaiting"))
        self.login("newhub@x.in", "Password1")
        assoc = h.associations.first()
        self.client.post(reverse("hub_respond_collector", args=[assoc.pk]), {"decision": "approve"})
        self.login("col1@x.in", "Password1")
        self.assertEqual(self.client.get(reverse("collector_dashboard")).status_code, 200)
        # customer registers -> instant access
        self.client.logout()
        r = self.client.post(reverse("register"), {"role": "customer", "full_name": "Cus One", "phone": "9876543212", "email": "cus1@x.in",
            "password": "Password1", "address": "Street 1", "city": "Pune", "pin_code": "411057"})
        self.assertRedirects(r, reverse("dashboard"), fetch_redirect_response=False)

    def test_role_protection(self):
        self.login("rhea@waste2worth.in")
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 302)
        self.assertEqual(self.client.get(reverse("hub_dashboard")).status_code, 302)

    def test_sell_flow_round_robin_and_inventory(self):
        mat = ScrapMaterial.objects.get(material_name="Newspaper")
        hub = CollectionHub.objects.get(hub_name="Kothrud Green Hub")
        # customer creates 2 sell requests
        self.login("rhea@waste2worth.in")
        for qty in (8, 4):
            r = self.client.post(reverse("customer_new_request"), {
                "hub": hub.hub_id, "request_type": "SELL", "pickup_address": "Flat 4B", "pickup_date": "2030-01-01", "slot": "11",
                "idx": ["0"], "material_0": mat.pk, "quantity_0": qty, "photo_0": photo()})
            self.assertEqual(r.status_code, 302, r.content.decode()[:500])
        reqs = list(PickupRequest.objects.filter(customer__user__email="rhea@waste2worth.in").order_by("-pk")[:2])[::-1]
        # estimated value stored
        self.assertEqual(float(reqs[0].items.first().estimated_value), 8 * 15)
        for pg in ("customer_dashboard", "customer_rates", "customer_new_request", "customer_requests"):
            self.assertEqual(self.client.get(reverse(pg)).status_code, 200)
        self.assertEqual(self.client.get(reverse("customer_request_detail", args=[reqs[0].pk])).status_code, 200)
        # hub approves both -> round robin gives different collectors
        self.login("kothrud@waste2worth.in")
        for pg in ("hub_dashboard", "hub_requests", "hub_collectors", "hub_assignments", "hub_verify", "hub_inventory"):
            self.assertEqual(self.client.get(reverse(pg)).status_code, 200, pg)
        for r in reqs:
            self.client.post(reverse("hub_approve", args=[r.pk]))
        a1, a2 = (CollectorAssignment.objects.get(request=r, assignment_status="ACTIVE") for r in reqs)
        self.assertNotEqual(a1.collector_id, a2.collector_id)
        # collector of first request
        first = a1.collector.user.email
        self.login(first)
        r0 = reqs[0]
        for pg in ("collector_dashboard", "collector_pickups", "collector_history"):
            self.assertEqual(self.client.get(reverse(pg)).status_code, 200, pg)
        self.assertEqual(self.client.get(reverse("collector_pickup_detail", args=[r0.pk])).status_code, 200)
        self.client.post(reverse("collector_on_the_way", args=[r0.pk]))
        self.client.post(reverse("collector_collected", args=[r0.pk]))
        item = r0.items.first()
        # cannot submit to the hub before the payment is recorded
        self.client.post(reverse("collector_submit", args=[r0.pk]))
        r0.refresh_from_db(); self.assertEqual(r0.request_status, RequestStatus.COLLECTED)
        # step 1: "Payment completed" records the weights and the cash payment
        self.client.post(reverse("collector_done", args=[r0.pk]), {f"weight_{item.pk}": "8.5"})
        r0.refresh_from_db(); self.assertEqual(r0.request_status, RequestStatus.COLLECTED)
        self.assertEqual(r0.customer_status, RequestStatus.COMPLETED)
        item.refresh_from_db(); self.assertEqual(float(item.final_value), 127.5)
        self.assertEqual(r0.payment.payment_status, "PAYMENT_COMPLETED")
        # step 2: "Submit to hub"
        self.client.post(reverse("collector_submit", args=[r0.pk]))
        r0.refresh_from_db(); self.assertEqual(r0.request_status, RequestStatus.SUBMITTED_TO_HUB)
        # hub verifies
        self.login("kothrud@waste2worth.in")
        before = HubInventory.objects.filter(hub=hub, material=mat).first()
        before = float(before.quantity) if before else 0
        self.assertEqual(self.client.get(reverse("hub_verify")).status_code, 200)
        self.client.post(reverse("hub_complete", args=[r0.pk]), {f"weight_{item.pk}": "8.4", "material_ok": "1"})
        r0.refresh_from_db(); self.assertEqual(r0.request_status, RequestStatus.COMPLETED)
        self.assertEqual(float(HubInventory.objects.get(hub=hub, material=mat).quantity), before + 8.4)
        # hub: reassign second request, view detail
        self.assertEqual(self.client.get(reverse("hub_request_detail", args=[reqs[1].pk])).status_code, 200)
        r = self.client.post(reverse("hub_reassign", args=[reqs[1].pk]), {"collector": "auto"})
        self.assertEqual(CollectorAssignment.objects.filter(request=reqs[1]).count(), 2)
        # customer sees the final value
        self.login("rhea@waste2worth.in")
        html = self.client.get(reverse("customer_request_detail", args=[r0.pk])).content.decode()
        self.assertIn("₹128", html)

    def test_donate_and_reject(self):
        mat = ScrapMaterial.objects.get(material_name="Iron")
        hub = CollectionHub.objects.get(hub_name="Kothrud Green Hub")
        self.login("rhea@waste2worth.in")
        self.client.post(reverse("customer_new_request"), {"hub": hub.hub_id, "request_type": "DONATE", "pickup_address": "A", "pickup_date": "2030-01-01",
            "slot": "9", "idx": ["0"], "material_0": mat.pk, "quantity_0": 5, "photo_0": photo()})
        req = PickupRequest.objects.order_by("-pk").first()
        self.assertIsNone(req.items.first().estimated_value)
        self.login("kothrud@waste2worth.in")
        self.client.post(reverse("hub_reject", args=[req.pk]), {"reason": "Capacity unavailable"})
        req.refresh_from_db(); self.assertEqual(req.request_status, "REJECTED")
        # Missing photo gives an error, no request created
        n = PickupRequest.objects.count()
        self.login("rhea@waste2worth.in")
        r = self.client.post(reverse("customer_new_request"), {"hub": hub.hub_id, "request_type": "SELL", "pickup_address": "A",
            "pickup_date": "2030-01-01", "slot": "9", "idx": ["0"], "material_0": mat.pk, "quantity_0": 5})
        self.assertEqual(r.status_code, 200); self.assertEqual(PickupRequest.objects.count(), n)

    def test_admin_pages_and_rates(self):
        self.login("admin@waste2worth.in", "Admin@123")
        for pg in ("admin_dashboard", "admin_hubs", "admin_users", "admin_materials", "admin_requests"):
            self.assertEqual(self.client.get(reverse(pg)).status_code, 200, pg)
        self.client.post(reverse("admin_material_add"), {"material_name": "Glass", "description": "", "market_rate": "5", "buying_rate": "3"})
        m = ScrapMaterial.objects.get(material_name="Glass")
        self.assertEqual(float(m.rate.company_buying_rate), 3)
        self.client.post(reverse("admin_material_edit", args=[m.pk]), {"material_name": "Glass", "market_rate": "6", "buying_rate": "4"})
        self.assertEqual(float(ScrapMaterial.objects.get(pk=m.pk).rate.company_buying_rate), 4)
        self.client.post(reverse("admin_material_delete", args=[m.pk]))
        self.assertFalse(ScrapMaterial.objects.filter(pk=m.pk).exists())
        # deactivate / activate user
        u = User.objects.get(email="rhea@waste2worth.in")
        self.client.post(reverse("admin_toggle_user", args=[u.pk]))
        u.refresh_from_db(); self.assertEqual(u.account_status, "INACTIVE")
        self.client.logout()
        r = self.client.post(reverse("login"), {"email": "rhea@waste2worth.in", "password": "Demo@1234"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.get(reverse("admin_requests") + "?q=W2W-1001").status_code, 302)


@needs_all_modules
class PasswordReset(TestCase):
    def setUp(self):
        call_command("seed_demo", verbosity=0)

    def test_forgot_password_flow(self):
        import re
        from django.core import mail
        self.assertEqual(self.client.get(reverse("password_reset")).status_code, 200)
        self.assertContains(self.client.get(reverse("login")), "Forgot password?")
        r = self.client.post(reverse("password_reset"), {"email": "rhea@waste2worth.in"})
        self.assertRedirects(r, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        link = re.search(r"https?://[^/]+(/reset/\S+)", mail.outbox[0].body).group(1)
        r = self.client.get(link, follow=True)
        self.assertEqual(r.status_code, 200)
        r = self.client.post(r.request["PATH_INFO"], {"new_password1": "BrandNew#2026", "new_password2": "BrandNew#2026"})
        self.assertRedirects(r, reverse("password_reset_complete"))
        self.client.logout()
        r = self.client.post(reverse("login"), {"email": "rhea@waste2worth.in", "password": "BrandNew#2026"})
        self.assertRedirects(r, reverse("dashboard"), fetch_redirect_response=False)

    def test_unknown_email_gives_same_response(self):
        from django.core import mail
        r = self.client.post(reverse("password_reset"), {"email": "nobody@x.in"})
        self.assertRedirects(r, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 0)
