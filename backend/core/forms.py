import re

from django import forms
from django.contrib.auth.forms import PasswordResetForm

from .models import ApprovalStatus, CollectionHub, User


def _ph(field, text, **attrs):
    field.widget.attrs.update({"placeholder": text, **attrs})


class LoginForm(forms.Form):
    email = forms.EmailField(label="Email address")
    password = forms.CharField(label="Password", widget=forms.PasswordInput)

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        _ph(self.fields["email"], "you@email.com", autocomplete="email")
        _ph(self.fields["password"], "••••••••", autocomplete="current-password")


class BaseRegisterForm(forms.Form):
    full_name = forms.CharField(label="Full name", max_length=100)
    phone = forms.CharField(label="Phone number", max_length=15)
    email = forms.EmailField(label="Email address", max_length=100)
    password = forms.CharField(label="Password", min_length=8, widget=forms.PasswordInput)

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        _ph(self.fields["full_name"], "Your full name")
        _ph(self.fields["phone"], "Enter 10 digit phone number", inputmode="tel")
        _ph(self.fields["email"], "you@email.com")
        _ph(self.fields["password"], "Minimum 8 characters", autocomplete="new-password")

    def clean_full_name(self):
        return self.cleaned_data["full_name"].strip()

    def clean_phone(self):
        phone = re.sub(r"[\s\-]", "", self.cleaned_data["phone"])
        if not re.fullmatch(r"(\+91)?[6-9]\d{9}|\d{10,13}", phone):
            raise forms.ValidationError("Enter a valid 10-digit phone number.")
        return phone

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email


def _pin(value):
    value = value.strip()
    if not re.fullmatch(r"\d{6}", value):
        raise forms.ValidationError("Enter a valid 6-digit PIN code.")
    return value


class CustomerRegisterForm(BaseRegisterForm):
    address = forms.CharField(label="Address", max_length=255)
    city = forms.CharField(label="City", max_length=100, initial="Pune")
    pin_code = forms.CharField(label="Pin code", max_length=10)

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        _ph(self.fields["address"], "House no., street")
        _ph(self.fields["city"], "Pune")
        _ph(self.fields["pin_code"], "eg. 411038", inputmode="numeric", maxlength="6")

    def clean_pin_code(self):
        return _pin(self.cleaned_data["pin_code"])


class CollectorRegisterForm(BaseRegisterForm):
    vehicle_no = forms.CharField(label="Vehicle number", max_length=20)
    hub = forms.ModelChoiceField(label="Select hub", queryset=CollectionHub.objects.none(), empty_label="Choose a collection hub")

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        _ph(self.fields["vehicle_no"], "MH 12 AB 1234")
        self.fields["hub"].queryset = CollectionHub.objects.filter(approval_status=ApprovalStatus.APPROVED).order_by("hub_name")
        self.fields["hub"].label_from_instance = lambda h: f"{h.hub_name} — {h.area}"

    def clean_vehicle_no(self):
        from .models import ScrapCollector
        v = re.sub(r"\s+", " ", self.cleaned_data["vehicle_no"].strip().upper())
        if ScrapCollector.objects.filter(vehicle_no__iexact=v).exists():
            raise forms.ValidationError("This vehicle number is already registered.")
        return v


class HubRegisterForm(BaseRegisterForm):
    hub_name = forms.CharField(label="Hub name", max_length=150)
    area = forms.CharField(label="Area", max_length=100)
    address = forms.CharField(label="Address", max_length=255)
    pin_code = forms.CharField(label="Pin code", max_length=10)

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        _ph(self.fields["hub_name"], "Your recycling hub")
        _ph(self.fields["area"], "Kothrud")
        _ph(self.fields["address"], "Full hub address")
        _ph(self.fields["pin_code"], "eg. 411038", inputmode="numeric", maxlength="6")

    def clean_pin_code(self):
        return _pin(self.cleaned_data["pin_code"])


REGISTER_FORMS = {
    "customer": CustomerRegisterForm,
    "collector": CollectorRegisterForm,
    "hub": HubRegisterForm,
}


class W2WPasswordResetForm(PasswordResetForm):
    """Our User has no is_active column, so pick users by e-mail (deactivated accounts get no mail)."""
    email = forms.EmailField(label="Email address", max_length=100)

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        _ph(self.fields["email"], "you@email.com", autocomplete="email")

    def get_users(self, email):
        from .models import AccountStatus
        for u in User.objects.filter(email__iexact=email).exclude(account_status=AccountStatus.INACTIVE):
            if u.has_usable_password():
                yield u
