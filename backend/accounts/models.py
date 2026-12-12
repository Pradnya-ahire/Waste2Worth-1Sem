from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models


class UserManager(BaseUserManager):
    """Custom manager for the email-based User model."""

    def create_user(self, email, full_name, phone, password=None, **extra_fields):
        """Create and save a regular user with a hashed password."""
        if not email:
            raise ValueError('Email address is required.')
        if not full_name:
            raise ValueError('Full name is required.')
        if not phone:
            raise ValueError('Phone number is required.')

        normalized_email = self.normalize_email(email)
        user = self.model(
            email=normalized_email,
            full_name=full_name.strip(),
            phone=phone.strip(),
            **extra_fields,
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, full_name, phone, password=None, **extra_fields):
        """Create and save an Admin superuser for the platform and Django admin."""
        extra_fields.setdefault('role', User.Role.ADMIN)
        extra_fields.setdefault('account_status', User.AccountStatus.ACTIVE)
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self.create_user(email, full_name, phone, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """Shared custom user model matching Table 1 (USER) in the Data Dictionary."""

    class Role(models.TextChoices):
        CUSTOMER = 'CUSTOMER', 'Customer'
        SCRAP_COLLECTOR = 'SCRAP_COLLECTOR', 'Scrap Collector'
        COLLECTION_HUB = 'COLLECTION_HUB', 'Collection Hub'
        ADMIN = 'ADMIN', 'Admin'

    class AccountStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'
        ACTIVE = 'ACTIVE', 'Active'
        INACTIVE = 'INACTIVE', 'Inactive'

    user_id = models.AutoField(primary_key=True)
    full_name = models.CharField(max_length=100)
    email = models.EmailField(max_length=100, unique=True)
    phone = models.CharField(max_length=15)
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.CUSTOMER,
    )
    account_status = models.CharField(
        max_length=20,
        choices=AccountStatus.choices,
        default=AccountStatus.PENDING,  # fail-safe: approval must be given explicitly
    )
    created_at = models.DateTimeField(auto_now_add=True)

    # Required by Django authentication and admin panel
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name', 'phone']

    def __str__(self):
        return f'{self.full_name} ({self.email})'