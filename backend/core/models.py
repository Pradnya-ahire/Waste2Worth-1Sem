"""Database models - mirror the approved Waste2Worth data dictionary."""
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.db.models import Max
from django.utils import timezone


class Role(models.TextChoices):
    CUSTOMER = "CUSTOMER", "Customer"
    SCRAP_COLLECTOR = "SCRAP_COLLECTOR", "Collector"
    COLLECTION_HUB = "COLLECTION_HUB", "Hub Manager"
    ADMIN = "ADMIN", "Admin"


class AccountStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"
    ACTIVE = "ACTIVE", "Active"
    INACTIVE = "INACTIVE", "Inactive"


class RequestStatus(models.TextChoices):
    REQUESTED = "REQUESTED", "Requested"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"
    ON_THE_WAY = "ON_THE_WAY", "On the way"
    COLLECTED = "COLLECTED", "Collected"
    SUBMITTED_TO_HUB = "SUBMITTED_TO_HUB", "Submitted to hub"
    COMPLETED = "COMPLETED", "Completed"


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError("Email is required")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("role", Role.ADMIN)
        extra.setdefault("account_status", AccountStatus.ACTIVE)
        extra.setdefault("full_name", "Administrator")
        extra.setdefault("phone", "0000000000")
        extra["is_staff"] = True
        extra["is_superuser"] = True
        user = self.create_user(email, password, **extra)
        AdminProfile.objects.get_or_create(user=user)
        return user


class User(AbstractBaseUser, PermissionsMixin):
    id = models.AutoField(primary_key=True, db_column="user_id")
    full_name = models.CharField(max_length=100)
    email = models.EmailField(max_length=100, unique=True)
    phone = models.CharField(max_length=15)
    role = models.CharField(max_length=20, choices=Role.choices)
    account_status = models.CharField(max_length=10, choices=AccountStatus.choices, default=AccountStatus.PENDING)
    created_at = models.DateTimeField(default=timezone.now)
    is_staff = models.BooleanField(default=False)  # only for /django-admin/ access

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name", "phone"]
    objects = UserManager()

    class Meta:
        db_table = "user"

    def __str__(self):
        return f"{self.full_name} ({self.role})"

    @property
    def initials(self):
        parts = self.full_name.split()
        return "".join(p[0] for p in parts[:2]).upper() or "U"

    @property
    def can_login(self):
        return self.account_status in (AccountStatus.ACTIVE, AccountStatus.APPROVED)


class Customer(models.Model):
    user = models.OneToOneField(User, primary_key=True, on_delete=models.CASCADE, db_column="user_id", related_name="customer")
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=100)
    pin_code = models.CharField(max_length=10)

    class Meta:
        db_table = "customer"

    def __str__(self):
        return self.user.full_name


class AvailabilityStatus(models.TextChoices):
    AVAILABLE = "AVAILABLE", "Available"
    UNAVAILABLE = "UNAVAILABLE", "Unavailable"


class ScrapCollector(models.Model):
    user = models.OneToOneField(User, primary_key=True, on_delete=models.CASCADE, db_column="user_id", related_name="collector")
    vehicle_no = models.CharField(max_length=20, unique=True, null=True, blank=True)
    availability_status = models.CharField(max_length=12, choices=AvailabilityStatus.choices, default=AvailabilityStatus.AVAILABLE)

    class Meta:
        db_table = "scrap_collector"

    def __str__(self):
        return self.user.full_name

    @property
    def is_available(self):
        return self.availability_status == AvailabilityStatus.AVAILABLE


class ApprovalStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"


class AdminProfile(models.Model):
    user = models.OneToOneField(User, primary_key=True, on_delete=models.CASCADE, db_column="user_id", related_name="admin_profile")

    class Meta:
        db_table = "admin"


class CollectionHub(models.Model):
    user = models.OneToOneField(User, primary_key=True, on_delete=models.CASCADE, db_column="user_id", related_name="hub")
    hub_id = models.PositiveIntegerField(unique=True, editable=False)
    hub_name = models.CharField(max_length=150)
    address = models.CharField(max_length=255)
    area = models.CharField(max_length=100)
    pin_code = models.CharField(max_length=10)
    approval_status = models.CharField(max_length=10, choices=ApprovalStatus.choices, default=ApprovalStatus.PENDING)
    registered_at = models.DateTimeField(default=timezone.now)
    approved_by_admin = models.ForeignKey(
        AdminProfile, null=True, blank=True, on_delete=models.SET_NULL, db_column="approved_by_admin_id", related_name="approved_hubs"
    )

    class Meta:
        db_table = "collection_hub"

    def save(self, *args, **kwargs):
        if self.hub_id is None:
            self.hub_id = (CollectionHub.objects.aggregate(m=Max("hub_id"))["m"] or 0) + 1
        super().save(*args, **kwargs)

    def __str__(self):
        return self.hub_name


class HubCollector(models.Model):
    association_id = models.AutoField(primary_key=True)
    collector = models.ForeignKey(ScrapCollector, on_delete=models.CASCADE, db_column="collector_user_id", related_name="associations")
    hub = models.ForeignKey(CollectionHub, to_field="hub_id", on_delete=models.CASCADE, db_column="hub_id", related_name="associations")
    requested_at = models.DateTimeField(default=timezone.now)
    association_status = models.CharField(max_length=10, choices=ApprovalStatus.choices, default=ApprovalStatus.PENDING)
    responded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "hub_collector"


class ScrapMaterial(models.Model):
    material_id = models.AutoField(primary_key=True)
    material_name = models.CharField(max_length=100, unique=True)
    description = models.TextField(null=True, blank=True)

    class Meta:
        db_table = "scrap_material"
        ordering = ["material_name"]

    def __str__(self):
        return self.material_name

    @property
    def code(self):
        return self.material_name[:2].upper()

    @property
    def rate(self):
        today = timezone.localdate()
        return (
            self.rates.filter(effective_from__lte=today).filter(models.Q(effective_to__isnull=True) | models.Q(effective_to__gte=today))
            .order_by("-effective_from", "-rate_id").first()
        )


class MaterialRate(models.Model):
    rate_id = models.AutoField(primary_key=True)
    material = models.ForeignKey(ScrapMaterial, on_delete=models.CASCADE, db_column="material_id", related_name="rates")
    market_rate = models.DecimalField(max_digits=10, decimal_places=2)
    company_buying_rate = models.DecimalField(max_digits=10, decimal_places=2)
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "material_rate"


class RequestType(models.TextChoices):
    SELL = "SELL", "Sell"
    DONATE = "DONATE", "Donate"


class PickupRequest(models.Model):
    request_id = models.AutoField(primary_key=True)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, db_column="customer_user_id", related_name="requests")
    hub = models.ForeignKey(CollectionHub, to_field="hub_id", on_delete=models.PROTECT, db_column="hub_id", related_name="requests")
    request_type = models.CharField(max_length=10, choices=RequestType.choices)
    preferred_datetime = models.DateTimeField()
    pickup_address = models.CharField(max_length=255)
    request_status = models.CharField(max_length=20, choices=RequestStatus.choices, default=RequestStatus.REQUESTED)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "pickup_request"
        ordering = ["-created_at", "-request_id"]

    # ---- display helpers -------------------------------------------------
    @property
    def display_id(self):
        return f"W2W-{1000 + self.request_id}"

    @property
    def is_sell(self):
        return self.request_type == RequestType.SELL

    @property
    def type_label(self):
        return self.get_request_type_display()

    @property
    def material_names(self):
        return ", ".join(i.material.material_name for i in self.items.all())

    @property
    def approx_total(self):
        return sum((i.approx_quantity for i in self.items.all()), 0)

    @property
    def actual_total(self):
        vals = [i.actual_weight for i in self.items.all() if i.actual_weight is not None]
        return sum(vals) if vals else None

    @property
    def weight_display(self):
        actual = self.actual_total
        return (f"{actual:g} kg" if actual is not None else f"{self.approx_total:g} kg")

    @property
    def estimated_total(self):
        if not self.is_sell:
            return None
        return sum((i.estimated_value or 0 for i in self.items.all()), 0)

    @property
    def final_total(self):
        vals = [i.final_value for i in self.items.all() if i.final_value is not None]
        return sum(vals) if vals else None

    @property
    def value_display(self):
        if not self.is_sell:
            return "—"
        final = self.final_total
        if final is not None:
            return f"₹{final:,.0f}"
        est = self.estimated_total
        return f"~₹{est:,.0f}" if est else "—"

    @property
    def active_assignment(self):
        return self.assignments.filter(assignment_status=AssignmentStatus.ACTIVE).select_related("collector__user").first()

    @property
    def collector(self):
        a = self.active_assignment
        return a.collector if a else None

    @property
    def status_class(self):
        return self.request_status.lower()

    @property
    def status_text(self):
        return self.request_status.replace("_", " ")

    @property
    def collection_settled(self):
        """True once the collector has recorded the weights and, for a Sell request, the cash payment.
        The customer's part is then finished. Submitting to the hub is only for the collector and the hub."""
        if self.is_sell:
            pay = getattr(self, "payment", None)
            return bool(pay and pay.payment_status == PaymentStatus.PAYMENT_COMPLETED)
        items = list(self.items.all())
        return bool(items) and all(i.actual_weight is not None for i in items)

    # What the customer sees: once the scrap is collected and paid it is all done for them,
    # so "Submitted to hub" (an internal hub step) is never shown to the customer.
    @property
    def customer_status(self):
        if self.request_status == RequestStatus.SUBMITTED_TO_HUB:
            return RequestStatus.COMPLETED
        if self.request_status == RequestStatus.COLLECTED and self.collection_settled:
            return RequestStatus.COMPLETED
        return self.request_status

    @property
    def customer_status_class(self):
        return self.customer_status.lower()

    @property
    def customer_status_text(self):
        return self.customer_status.replace("_", " ")


class AssignmentStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    REASSIGNED = "REASSIGNED", "Reassigned"
    COMPLETED = "COMPLETED", "Completed"


class CollectorAssignment(models.Model):
    assignment_id = models.AutoField(primary_key=True)
    request = models.ForeignKey(PickupRequest, on_delete=models.CASCADE, db_column="request_id", related_name="assignments")
    collector = models.ForeignKey(ScrapCollector, on_delete=models.PROTECT, db_column="collector_user_id", related_name="assignments")
    assignment_status = models.CharField(max_length=12, choices=AssignmentStatus.choices, default=AssignmentStatus.ACTIVE)
    assigned_at = models.DateTimeField(default=timezone.now)
    round_robin_seq = models.IntegerField()

    class Meta:
        db_table = "collector_assignment"
        ordering = ["-assigned_at", "-assignment_id"]


class RequestItem(models.Model):
    request_item_id = models.AutoField(primary_key=True)
    request = models.ForeignKey(PickupRequest, on_delete=models.CASCADE, db_column="request_id", related_name="items")
    material = models.ForeignKey(ScrapMaterial, on_delete=models.PROTECT, db_column="material_id", related_name="request_items")
    approx_quantity = models.DecimalField(max_digits=10, decimal_places=2)
    estimated_value = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    actual_weight = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    final_value = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    applied_buying_rate = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    class Meta:
        db_table = "request_item"


class RequestPhoto(models.Model):
    photo_id = models.AutoField(primary_key=True)
    request_item = models.ForeignKey(RequestItem, on_delete=models.CASCADE, db_column="request_item_id", related_name="photos")
    photo_path = models.ImageField(upload_to="scrap_photos/%Y/%m/", max_length=255)
    uploaded_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "request_photo"


class PaymentStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    PAYMENT_COMPLETED = "PAYMENT_COMPLETED", "Payment completed"


class Payment(models.Model):
    payment_id = models.AutoField(primary_key=True)
    request = models.OneToOneField(PickupRequest, on_delete=models.CASCADE, db_column="request_id", related_name="payment")
    paid_by_collector = models.ForeignKey(
        ScrapCollector, null=True, blank=True, on_delete=models.SET_NULL, db_column="paid_by_collector_user_id", related_name="payments"
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_status = models.CharField(max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.PENDING)
    payment_mode = models.CharField(max_length=10, default="CASH")
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "payment"


class RequestStatusLog(models.Model):
    log_id = models.AutoField(primary_key=True)
    request = models.ForeignKey(PickupRequest, on_delete=models.CASCADE, db_column="request_id", related_name="status_logs")
    old_status = models.CharField(max_length=50, null=True, blank=True)
    new_status = models.CharField(max_length=50)
    remarks = models.CharField(max_length=255, null=True, blank=True)
    changed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "request_status_log"
        ordering = ["changed_at", "log_id"]


class HubInventory(models.Model):
    inventory_id = models.AutoField(primary_key=True)
    hub = models.ForeignKey(CollectionHub, to_field="hub_id", on_delete=models.CASCADE, db_column="hub_id", related_name="inventory")
    material = models.ForeignKey(ScrapMaterial, on_delete=models.CASCADE, db_column="material_id", related_name="inventory")
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    last_updated = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "hub_inventory"
        constraints = [models.UniqueConstraint(fields=["hub", "material"], name="uniq_hub_material")]
