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
    AccountStatus, ApprovalStatus, CollectionHub, Customer, MaterialRate, PickupRequest,
    RequestItem, RequestType, Role, ScrapMaterial, User,
)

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
