from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Custom admin for extended User model"""
    
    # Display fields in list view
    list_display = [
        'email', 'username', 'get_full_name', 'is_verified', 
        'is_wallet_enabled', 'is_active', 'date_joined'
    ]
    
    # Filters in right sidebar
    list_filter = [
        'email_verified', 'phone_verified', 'is_wallet_enabled', 
        'is_active', 'is_staff', 'is_superuser', 'date_joined'
    ]
    
    # Search fields
    search_fields = ['email', 'username', 'first_name', 'last_name', 'phone_number']
    
    # Make email and phone editable in list
    list_editable = ['is_wallet_enabled']
    
    # Custom fieldsets for the edit form
    fieldsets = (
        (None, {
            'fields': ('username', 'password')
        }),
        ('Personal info', {
            'fields': ('first_name', 'last_name', 'email', 'phone_number', 'date_of_birth')
        }),
        ('Verification Status', {
            'fields': ('email_verified', 'phone_verified', 'is_wallet_enabled'),
            'classes': ('wide',),
        }),
        ('Permissions', {
            'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions'),
        }),
        ('Important dates', {
            'fields': ('last_login',),  # REMOVED date_joined - it's read-only
        }),
    )
    
    # Fields for adding new user
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'email', 'phone_number', 'password1', 'password2'),
        }),
        ('Personal info', {
            'fields': ('first_name', 'last_name'),
        }),
        ('Verification', {
            'fields': ('email_verified', 'phone_verified', 'is_wallet_enabled'),
        }),
    )
    
    # Read-only fields that cannot be edited
    readonly_fields = ('date_joined',)  # Make date_joined read-only
    
    # Ordering
    ordering = ('-date_joined',)
    
    def is_verified(self, obj):
        """Custom field to show verification status"""
        return obj.is_verified
    is_verified.boolean = True
    is_verified.short_description = 'Verified'
    
    def get_full_name(self, obj):
        """Custom field to show full name"""
        return obj.get_full_name() or obj.username
    get_full_name.short_description = 'Full Name'