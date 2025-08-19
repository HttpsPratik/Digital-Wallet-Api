from django.db import models
from django.core.validators import MinValueValidator
from decimal import Decimal
import uuid
from authentication.models import User

class Wallet(models.Model):
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='wallet')
    
    # Balance Information
    balance = models.DecimalField(
        max_digits=12, 
        decimal_places=2, 
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))]  
    )
    
    # Currency support (for future internationalization)
    currency = models.CharField(max_length=3, default='USD')
    
    # Wallet Status
    is_active = models.BooleanField(default=True)
    is_frozen = models.BooleanField(default=False)  
    
    # Limits (can be customized per user)
    daily_limit = models.DecimalField(
        max_digits=12, 
        decimal_places=2, 
        default=Decimal('10000.00')
    )
    monthly_limit = models.DecimalField(
        max_digits=12, 
        decimal_places=2, 
        default=Decimal('50000.00')
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_transaction_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'wallets'
        indexes = [
            models.Index(fields=['user']),
            models.Index(fields=['created_at']),
            models.Index(fields=['balance']),  
        ]
    
    def __str__(self):
        return f"Wallet for {self.user.email} - Balance: ${self.balance}"
    
    def can_debit(self, amount):
        """Check if wallet has sufficient balance"""
        return self.balance >= amount and self.is_active and not self.is_frozen
