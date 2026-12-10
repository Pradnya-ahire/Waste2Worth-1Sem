from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Admin configuration for the custom email-based User model."""

    list_display = ('user_id', 'full_name', 'email', 'phone', 'role', 'account_status', 'is_active')
    list_filter = ('role', 'account_status', 'is_active', 'is_staff')
    search_fields = ('full_name', 'email', 'phone')
    ordering = ('user_id',)
    readonly_fields = ('created_at', 'last_login')

    fieldsets = (
        ('Login Credentials', {'fields': ('email', 'password')}),
        ('Personal Info', {'fields': ('full_name', 'phone')}),
        ('Role & Account Status', {'fields': ('role', 'account_status')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Important Dates', {'fields': ('last_login', 'created_at')}),
    )

    add_fieldsets = (
        (
            None,
            {
                'classes': ('wide',),
                'fields': (
                    'email',
                    'full_name',
                    'phone',
                    'role',
                    'account_status',
                    'password1',
                    'password2',
                    'is_active',
                    'is_staff',
                ),
            },
        ),
    )

