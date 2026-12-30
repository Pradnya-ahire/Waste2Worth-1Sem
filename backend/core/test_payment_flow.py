"""The collector's two steps and what the customer sees.

Step 1 "Payment completed" (Sell) or "Done" (Donation): records the weights and the cash payment.
        The customer's request is then Completed.
Step 2 "Submit to hub": only the collector and the hub see this step.

Needs all 5 modules, so it runs after both branches are merged.
Run with:  python backend/manage.py test core.test_payment_flow
"""
import importlib.util
import io
import re
import unittest

from django.core.management import call_command
from django.test import Client, TestCase

from .models import Payment, PickupRequest, RequestStatus, User

ALL_MODULES = all(importlib.util.find_spec(f"core.routes.m{i}") for i in range(1, 6))


def login(email):
    c = Client()
    c.force_login(User.objects.get(email=email))
    return c


def badge(html):
    return re.search(r'class="badge badge-[a-z_]+">([^<]+)</span></div>', html).group(1)


@unittest.skipUnless(ALL_MODULES, "needs all 5 modules (merge both branches first)")
class PaymentFlowTest(TestCase):
    def setUp(self):
        call_command("seed_demo", stdout=io.StringIO())
        # Found by what they are, not by id: MySQL keeps counting ids between tests.
        self.sell = PickupRequest.objects.get(request_type="SELL", request_status=RequestStatus.ON_THE_WAY)
        self.cust = login(self.sell.customer.user.email)
        self.col = login("rohan@waste2worth.in")
        self.hub = login("kothrud@waste2worth.in")

    def weights(self, req):
        return {f"weight_{i.pk}": "2" for i in req.items.all()}

    def customer_page(self, req):
        return self.cust.get(f"/customer/requests/{req.pk}/").content.decode()

    def test_collector_sees_two_separate_steps(self):
        self.col.post(f"/collector/pickups/{self.sell.pk}/collected/")
        page = self.col.get(f"/collector/pickups/{self.sell.pk}/").content.decode()
        self.assertIn("Payment completed</button>", page)           # step 1
        self.assertNotIn("Submit to hub</button>", page)            # step 2 is not there yet
        self.col.post(f"/collector/pickups/{self.sell.pk}/done/", self.weights(self.sell))
        page = self.col.get(f"/collector/pickups/{self.sell.pk}/").content.decode()
        self.assertNotIn("Payment completed</button>", page)
        self.assertIn("Submit to hub</button>", page)
        self.assertNotIn("weight-input", page)                      # weights are already saved

    def test_sell_request_is_completed_for_customer_after_payment_button(self):
        req = self.sell
        self.assertEqual(badge(self.customer_page(req)), "ON THE WAY")
        self.col.post(f"/collector/pickups/{req.pk}/collected/")
        self.assertEqual(badge(self.customer_page(req)), "COLLECTED")
        self.col.post(f"/collector/pickups/{req.pk}/done/", self.weights(req))
        req.refresh_from_db()
        self.assertEqual(req.request_status, RequestStatus.COLLECTED)      # real status: not at the hub yet
        self.assertEqual(req.payment.payment_status, "PAYMENT_COMPLETED")
        page = self.customer_page(req)
        self.assertEqual(badge(page), "COMPLETED")
        self.assertIn("Payment completed", page)
        self.assertNotIn("Submitted to hub", page)
        self.assertNotIn("Submitted To Hub", page)

    def test_cannot_submit_to_hub_before_payment(self):
        req = self.sell
        self.col.post(f"/collector/pickups/{req.pk}/collected/")
        self.col.post(f"/collector/pickups/{req.pk}/submit/")
        req.refresh_from_db()
        self.assertEqual(req.request_status, RequestStatus.COLLECTED)

    def test_payment_button_needs_valid_weights_and_works_once(self):
        req = self.sell
        self.col.post(f"/collector/pickups/{req.pk}/collected/")
        self.col.post(f"/collector/pickups/{req.pk}/done/", {})             # no weights
        self.assertFalse(Payment.objects.filter(request=req).exists())
        self.col.post(f"/collector/pickups/{req.pk}/done/", self.weights(req))
        self.col.post(f"/collector/pickups/{req.pk}/done/", self.weights(req))   # pressed twice
        self.assertEqual(Payment.objects.filter(request=req).count(), 1)

    def test_submit_to_hub_is_internal_and_the_hub_still_sees_it(self):
        req = self.sell
        self.col.post(f"/collector/pickups/{req.pk}/collected/")
        self.col.post(f"/collector/pickups/{req.pk}/done/", self.weights(req))
        self.assertNotIn(req.display_id, self.hub.get("/hub/verify/").content.decode())   # not at the hub yet
        self.col.post(f"/collector/pickups/{req.pk}/submit/")
        req.refresh_from_db()
        self.assertEqual(req.request_status, RequestStatus.SUBMITTED_TO_HUB)
        self.assertIn(req.display_id, self.hub.get("/hub/verify/").content.decode())
        hub_page = self.hub.get(f"/hub/requests/{req.pk}/").content.decode()
        self.assertIn("Submitted to hub", hub_page)
        col_page = self.col.get(f"/collector/pickups/{req.pk}/").content.decode()
        self.assertIn("Submitted to the hub", col_page)
        cust_page = self.customer_page(req)
        self.assertEqual(badge(cust_page), "COMPLETED")
        self.assertNotIn("Submitted to hub", cust_page)

    def test_donation_done_button_completes_it_for_customer(self):
        req = PickupRequest.objects.get(request_type="DONATE", request_status=RequestStatus.APPROVED)
        self.assertFalse(req.is_sell)
        col = login(req.collector.user.email)
        cust = login(req.customer.user.email)
        col.post(f"/collector/pickups/{req.pk}/on-the-way/")
        col.post(f"/collector/pickups/{req.pk}/collected/")
        self.assertIn("Done</button>", col.get(f"/collector/pickups/{req.pk}/").content.decode())
        col.post(f"/collector/pickups/{req.pk}/done/", self.weights(req))
        req.refresh_from_db()
        self.assertEqual(req.request_status, RequestStatus.COLLECTED)
        self.assertEqual(req.customer_status, RequestStatus.COMPLETED)
        self.assertFalse(Payment.objects.filter(request=req).exists())      # a donation has no payment
        page = cust.get(f"/customer/requests/{req.pk}/").content.decode()
        self.assertEqual(badge(page), "COMPLETED")
        self.assertNotIn("Payment completed", page)
        col.post(f"/collector/pickups/{req.pk}/submit/")
        req.refresh_from_db()
        self.assertEqual(req.request_status, RequestStatus.SUBMITTED_TO_HUB)

    def test_customer_dashboard_and_filter_after_payment(self):
        req = self.sell
        self.col.post(f"/collector/pickups/{req.pk}/collected/")
        before = self.cust.get("/customer/").context["active_count"]
        self.col.post(f"/collector/pickups/{req.pk}/done/", self.weights(req))
        dash = self.cust.get("/customer/")
        self.assertEqual(dash.context["active_count"], before - 1)
        done_list = self.cust.get("/customer/requests/?status=COMPLETED").content.decode()
        self.assertIn(req.display_id, done_list)
        collected_list = self.cust.get("/customer/requests/?status=COLLECTED").content.decode()
        self.assertNotIn(req.display_id, collected_list)
        self.assertNotIn('value="SUBMITTED_TO_HUB"', done_list)
