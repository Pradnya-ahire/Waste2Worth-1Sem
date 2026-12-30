"""Module 2 tests: customer pages, rates API and creating a scrap pickup request.

Run with:  python backend/manage.py test core.test_module2_customer
"""
import io
import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .models import (
    AccountStatus, ApprovalStatus, CollectionHub, Customer, MaterialRate, Payment, PaymentStatus,
    PickupRequest, RequestItem, RequestStatus, RequestType, Role, ScrapMaterial, User,
)
from .services import set_status
from .views.shared import build_timeline

MEDIA = tempfile.mkdtemp(prefix="w2w_test_media_")


def photo(name="scrap.jpg"):
    buf = io.BytesIO()
    Image.new("RGB", (20, 20), "green").save(buf, "JPEG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


@override_settings(MEDIA_ROOT=MEDIA)
class CustomerModuleTest(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.user = User.objects.create_user(
            "rhea@example.com", "Strong@1234", role=Role.CUSTOMER,
            account_status=AccountStatus.ACTIVE, full_name="Rhea Kulkarni", phone="9876543210",
        )
        Customer.objects.create(user=self.user, address="12 MG Road", city="Pune", pin_code="411038")
        hub_user = User.objects.create_user(
            "hub@example.com", "Strong@1234", role=Role.COLLECTION_HUB,
            account_status=AccountStatus.ACTIVE, full_name="Hub Owner", phone="9123456780",
        )
        self.hub = CollectionHub.objects.create(
            user=hub_user, hub_name="Kothrud Green Hub", area="Kothrud", address="Plot 4",
            pin_code="411038", approval_status=ApprovalStatus.APPROVED,
        )
        self.material = ScrapMaterial.objects.create(material_name="Newspaper")
        MaterialRate.objects.create(
            material=self.material, market_rate=Decimal("18"), company_buying_rate=Decimal("15"),
            effective_from=timezone.localdate() - timedelta(days=1),
        )

    def request_data(self, **extra):
        day = timezone.localdate() + timedelta(days=2)
        data = {
            "hub": self.hub.hub_id, "request_type": "SELL", "pickup_address": "12 MG Road, Pune 411038",
            "pickup_date": day.isoformat(), "slot": "9", "idx": ["0"],
            "material_0": self.material.pk, "quantity_0": "8", "photo_0": photo(),
        }
        data.update(extra)
        return data

    # ---- API
    def test_rates_api_lists_current_rate(self):
        data = self.client.get("/api/rates/").json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["material"], "Newspaper")

    def test_hub_search_by_pin_code(self):
        data = self.client.get("/api/hubs/?q=411038").json()
        self.assertEqual(data[0]["hub_name"], "Kothrud Green Hub")

    # ---- pages
    def test_customer_pages_load(self):
        self.client.force_login(self.user)
        for name in ("customer_dashboard", "customer_rates", "customer_new_request", "customer_requests"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_customer_pages_need_login(self):
        r = self.client.get(reverse("customer_dashboard"))
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse("login"), r["Location"])

    # ---- new request
    def test_create_sell_request(self):
        self.client.force_login(self.user)
        r = self.client.post(reverse("customer_new_request"), self.request_data())
        req = PickupRequest.objects.get()
        self.assertRedirects(r, reverse("customer_request_detail", args=[req.pk]), fetch_redirect_response=False)
        self.assertEqual(req.request_type, RequestType.SELL)
        self.assertEqual(req.hub, self.hub)
        item = RequestItem.objects.get(request=req)
        self.assertEqual(item.approx_quantity, Decimal("8"))
        self.assertEqual(item.estimated_value, Decimal("120.00"))   # 8 kg x Rs 15

    def test_create_donate_request_has_no_price(self):
        self.client.force_login(self.user)
        self.client.post(reverse("customer_new_request"), self.request_data(request_type="DONATE"))
        item = RequestItem.objects.get()
        self.assertIsNone(item.estimated_value)

    def test_request_without_photo_is_rejected(self):
        self.client.force_login(self.user)
        data = self.request_data()
        del data["photo_0"]
        r = self.client.post(reverse("customer_new_request"), data)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(PickupRequest.objects.count(), 0)

    def test_request_with_zero_quantity_is_rejected(self):
        self.client.force_login(self.user)
        self.client.post(reverse("customer_new_request"), self.request_data(quantity_0="0", photo_0=photo()))
        self.assertEqual(PickupRequest.objects.count(), 0)

    def test_request_for_past_date_is_rejected(self):
        self.client.force_login(self.user)
        past = (timezone.localdate() - timedelta(days=3)).isoformat()
        self.client.post(reverse("customer_new_request"), self.request_data(pickup_date=past, photo_0=photo()))
        self.assertEqual(PickupRequest.objects.count(), 0)

    def test_my_requests_page_shows_new_request(self):
        self.client.force_login(self.user)
        self.client.post(reverse("customer_new_request"), self.request_data())
        req = PickupRequest.objects.get()
        r = self.client.get(reverse("customer_requests"))
        self.assertContains(r, req.display_id)

    # ---- progress list: payment step and what the customer sees
    def make_request(self, request_type="SELL"):
        self.client.force_login(self.user)
        self.client.post(reverse("customer_new_request"), self.request_data(request_type=request_type))
        return PickupRequest.objects.get()

    def collect_and_pay(self, req):
        """What the collector's 'Payment completed' button does: the cash payment is recorded."""
        set_status(req, RequestStatus.COLLECTED, "Scrap collected from customer")
        Payment.objects.create(
            request=req, amount=Decimal("120"), payment_status=PaymentStatus.PAYMENT_COMPLETED,
            paid_at=timezone.now(),
        )
        return PickupRequest.objects.get(pk=req.pk)

    def submit_to_hub(self, req):
        """What the collector's 'Submit to hub' button does (step 2, internal)."""
        set_status(req, RequestStatus.SUBMITTED_TO_HUB, "Submitted to the hub for verification")
        return PickupRequest.objects.get(pk=req.pk)

    def test_sell_request_has_payment_step_after_collected(self):
        req = self.make_request("SELL")
        stages = build_timeline(req)
        titles = [s["title"] for s in stages]
        self.assertEqual(titles.index("Payment completed"), titles.index("Collected") + 1)
        self.assertFalse(next(s for s in stages if s["title"] == "Payment completed")["done"])

    def test_payment_step_is_done_when_cash_is_paid(self):
        req = self.collect_and_pay(self.make_request("SELL"))
        step = next(s for s in build_timeline(req) if s["title"] == "Payment completed")
        self.assertTrue(step["done"])
        self.assertIn("120.00", step["sub"])

    def test_donation_has_no_payment_step(self):
        req = self.make_request("DONATE")
        self.assertNotIn("Payment completed", [s["title"] for s in build_timeline(req)])

    def test_customer_is_completed_as_soon_as_payment_is_recorded(self):
        req = self.collect_and_pay(self.make_request("SELL"))
        self.assertEqual(req.request_status, RequestStatus.COLLECTED)        # not submitted to the hub yet
        self.assertTrue(req.collection_settled)
        self.assertEqual(req.customer_status, RequestStatus.COMPLETED)
        customer_steps = build_timeline(req, for_customer=True)
        self.assertTrue(all(s["done"] for s in customer_steps))
        hub_steps = {s["title"]: s["done"] for s in build_timeline(req)}
        self.assertTrue(hub_steps["Payment completed"])
        self.assertFalse(hub_steps["Submitted to hub"])                      # still waiting for the collector

    def test_unpaid_request_is_not_completed_for_customer(self):
        req = self.make_request("SELL")
        set_status(req, RequestStatus.COLLECTED, "Scrap collected from customer")
        req = PickupRequest.objects.get(pk=req.pk)
        self.assertFalse(req.collection_settled)
        self.assertEqual(req.customer_status, RequestStatus.COLLECTED)

    def test_customer_timeline_has_no_submitted_to_hub_step(self):
        req = self.submit_to_hub(self.collect_and_pay(self.make_request("SELL")))
        titles = [s["title"] for s in build_timeline(req, for_customer=True)]
        self.assertNotIn("Submitted to hub", titles)
        self.assertEqual(titles[-2:], ["Payment completed", "Completed"])

    def test_hub_timeline_still_has_submitted_to_hub_step(self):
        req = self.submit_to_hub(self.collect_and_pay(self.make_request("SELL")))
        steps = {s["title"]: s["done"] for s in build_timeline(req)}
        self.assertTrue(steps["Submitted to hub"])

    def test_customer_pages_never_show_submitted_to_hub(self):
        req = self.submit_to_hub(self.collect_and_pay(self.make_request("SELL")))
        self.assertEqual(req.request_status, RequestStatus.SUBMITTED_TO_HUB)   # real status is unchanged
        detail = self.client.get(reverse("customer_request_detail", args=[req.pk]))
        for text in ("Submitted to hub", "SUBMITTED TO HUB", "Submitted To Hub"):
            self.assertNotContains(detail, text)
        self.assertContains(detail, "Payment completed")
        listing = self.client.get(reverse("customer_requests"))
        self.assertNotContains(listing, "SUBMITTED TO HUB")
        self.assertContains(listing, "COMPLETED")

    def test_customer_dashboard_counts_paid_request_as_done(self):
        self.collect_and_pay(self.make_request("SELL"))     # paid, but not yet submitted to the hub
        r = self.client.get(reverse("customer_dashboard"))
        self.assertEqual(r.context["active_count"], 0)

    def test_customer_completed_filter_includes_paid_requests(self):
        req = self.collect_and_pay(self.make_request("SELL"))
        done = self.client.get(reverse("customer_requests") + "?status=COMPLETED")
        self.assertContains(done, req.display_id)
        self.assertNotContains(done, 'value="SUBMITTED_TO_HUB"')
        collected = self.client.get(reverse("customer_requests") + "?status=COLLECTED")
        self.assertNotContains(collected, req.display_id)

