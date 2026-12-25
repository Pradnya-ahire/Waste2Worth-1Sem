"""Module 1 tests: landing page, register, login, logout and forgot password.

Run with:  python backend/manage.py test core.test_module1_auth
"""
import re

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from .models import AccountStatus, Customer, Role, User

CUSTOMER_DATA = {
    "full_name": "Test Customer",
    "phone": "9876543210",
    "email": "test.customer@example.com",
    "password": "Strong@1234",
    "address": "12 MG Road",
    "city": "Pune",
    "pin_code": "411038",
}


def make_customer(email="rhea@example.com", password="Strong@1234"):
    user = User.objects.create_user(
        email, password, role=Role.CUSTOMER, account_status=AccountStatus.ACTIVE,
        full_name="Rhea Kulkarni", phone="9876543210",
    )
    Customer.objects.create(user=user, address="12 MG Road", city="Pune", pin_code="411038")
    return user


class PublicPagesTest(TestCase):
    def test_landing_page_loads(self):
        r = self.client.get(reverse("landing"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Waste2Worth")

    def test_login_and_register_pages_load(self):
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)
        for role in ("customer", "collector", "hub"):
            r = self.client.get(reverse("register") + f"?role={role}")
            self.assertEqual(r.status_code, 200)

    def test_dashboard_needs_login(self):
        r = self.client.get(reverse("dashboard"))
        self.assertRedirects(r, reverse("login"), fetch_redirect_response=False)


class RegisterTest(TestCase):
    def test_customer_can_register_and_is_logged_in(self):
        r = self.client.post(reverse("register"), CUSTOMER_DATA)
        self.assertRedirects(r, reverse("dashboard"), fetch_redirect_response=False)
        user = User.objects.get(email="test.customer@example.com")
        self.assertEqual(user.role, Role.CUSTOMER)
        self.assertEqual(user.account_status, AccountStatus.ACTIVE)
        self.assertTrue(Customer.objects.filter(user=user, pin_code="411038").exists())

    def test_duplicate_email_is_rejected(self):
        make_customer("test.customer@example.com")
        r = self.client.post(reverse("register"), CUSTOMER_DATA)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "already exists")
        self.assertEqual(User.objects.filter(email="test.customer@example.com").count(), 1)

    def test_short_password_is_rejected(self):
        r = self.client.post(reverse("register"), {**CUSTOMER_DATA, "password": "abc"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(email="test.customer@example.com").exists())

    def test_wrong_pin_code_is_rejected(self):
        r = self.client.post(reverse("register"), {**CUSTOMER_DATA, "pin_code": "12"})
        self.assertContains(r, "6-digit PIN")
        self.assertFalse(User.objects.filter(email="test.customer@example.com").exists())

    def test_wrong_phone_number_is_rejected(self):
        r = self.client.post(reverse("register"), {**CUSTOMER_DATA, "phone": "123"})
        self.assertContains(r, "valid 10-digit phone")

    def test_hub_registration_waits_for_approval(self):
        data = {
            "role": "hub", "full_name": "Hub Owner", "phone": "9123456780", "email": "hub@example.com",
            "password": "Strong@1234", "hub_name": "Test Hub", "area": "Kothrud",
            "address": "Plot 4, Kothrud", "pin_code": "411038",
        }
        r = self.client.post(reverse("register"), data)
        self.assertRedirects(r, reverse("awaiting"), fetch_redirect_response=False)
        hub_user = User.objects.get(email="hub@example.com")
        self.assertEqual(hub_user.role, Role.COLLECTION_HUB)
        self.assertEqual(hub_user.account_status, AccountStatus.PENDING)


class LoginLogoutTest(TestCase):
    def setUp(self):
        self.user = make_customer()

    def test_login_with_correct_password(self):
        r = self.client.post(reverse("login"), {"email": "rhea@example.com", "password": "Strong@1234"})
        self.assertRedirects(r, reverse("dashboard"), fetch_redirect_response=False)

    def test_login_with_wrong_password_shows_error(self):
        r = self.client.post(reverse("login"), {"email": "rhea@example.com", "password": "wrong-pass"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Invalid email or password")

    def test_logout_ends_the_session(self):
        self.client.post(reverse("login"), {"email": "rhea@example.com", "password": "Strong@1234"})
        r = self.client.post(reverse("logout"))
        self.assertRedirects(r, reverse("login"), fetch_redirect_response=False)
        r = self.client.get(reverse("dashboard"))
        self.assertRedirects(r, reverse("login"), fetch_redirect_response=False)

    def test_logout_needs_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)

    def test_pending_user_sees_awaiting_page(self):
        User.objects.create_user(
            "pending@example.com", "Strong@1234", role=Role.COLLECTION_HUB,
            account_status=AccountStatus.PENDING, full_name="Pending Hub", phone="9123456780",
        )
        r = self.client.post(reverse("login"), {"email": "pending@example.com", "password": "Strong@1234"})
        self.assertRedirects(r, reverse("awaiting"), fetch_redirect_response=False)


class ForgotPasswordTest(TestCase):
    def setUp(self):
        make_customer()

    def test_reset_email_and_new_password(self):
        self.assertEqual(self.client.get(reverse("password_reset")).status_code, 200)
        r = self.client.post(reverse("password_reset"), {"email": "rhea@example.com"})
        self.assertRedirects(r, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        link = re.search(r"https?://[^/]+(/reset/\S+)", mail.outbox[0].body).group(1)
        r = self.client.get(link, follow=True)
        self.assertEqual(r.status_code, 200)
        r = self.client.post(r.request["PATH_INFO"], {"new_password1": "BrandNew#2026", "new_password2": "BrandNew#2026"})
        self.assertRedirects(r, reverse("password_reset_complete"))
        r = self.client.post(reverse("login"), {"email": "rhea@example.com", "password": "BrandNew#2026"})
        self.assertRedirects(r, reverse("dashboard"), fetch_redirect_response=False)

    def test_unknown_email_gets_same_page_and_no_mail(self):
        r = self.client.post(reverse("password_reset"), {"email": "nobody@example.com"})
        self.assertRedirects(r, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 0)
