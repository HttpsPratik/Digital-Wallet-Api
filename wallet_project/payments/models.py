from django.db import models
import uuid
from authentication.models import User
from transactions.models import Transaction

class QRPayment(models.Model):
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # QR Code Details
    qr_code = models.CharField(max_length=255, unique=True, db_index=True)
    qr_image = models.ImageField(upload_to='qr_codes/', null=True, blank=True)
    
    # Payment Information
    merchant = models.ForeignKey(
        User, 
        on_delete=models.CASCADE, 
        related_name='qr_payments_received'
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default='USD')
    description = models.CharField(max_length=255, blank=True)
    
    # Status and Completion
    is_active = models.BooleanField(default=True)
    is_single_use = models.BooleanField(default=True)  # QR expires after one use
    completed_transaction = models.ForeignKey(
        Transaction, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True
    )
    
    # Expiration
    expires_at = models.DateTimeField(null=True, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'qr_payments'
        indexes = [
            models.Index(fields=['qr_code']),
            models.Index(fields=['merchant', 'created_at']),
            models.Index(fields=['is_active', 'expires_at']),
        ]
    
    def __str__(self):
        return f"QR Payment: ${self.amount} for {self.merchant.email}"
    
    @property
    def is_expired(self):
        """Check if QR code has expired"""
        if not self.expires_at:
            return False
        from django.utils import timezone
        return timezone.now() > self.expires_at
    
    @property
    def is_usable(self):
        """Check if QR code can still be used"""
        return (
            self.is_active and 
            not self.is_expired and 
            not self.completed_transaction
        )