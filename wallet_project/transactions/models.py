from django.db import models
from django.core.validators import MinValueValidator
from decimal import Decimal
import uuid
from authentication.models import User
from wallets.models import Wallet

class TransactionType(models.TextChoices):
 
    DEPOSIT = 'DEPOSIT', 'Deposit'          
    WITHDRAWAL = 'WITHDRAWAL', 'Withdrawal'   
    TRANSFER = 'TRANSFER', 'Transfer'         
    PAYMENT = 'PAYMENT', 'Payment'           
    FEE = 'FEE', 'Fee'                       
    REFUND = 'REFUND', 'Refund'             


class TransactionStatus(models.TextChoices):

    PENDING = 'PENDING', 'Pending'           
    PROCESSING = 'PROCESSING', 'Processing'   
    COMPLETED = 'COMPLETED', 'Completed'     
    FAILED = 'FAILED', 'Failed'             
    CANCELLED = 'CANCELLED', 'Cancelled'     
    REFUNDED = 'REFUNDED', 'Refunded'       


class Transaction(models.Model):
   
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # Transaction Identification
    transaction_id = models.CharField(max_length=50, unique=True, db_index=True)
    reference_number = models.CharField(max_length=100, null=True, blank=True)
    
    # Transaction Details
    transaction_type = models.CharField(
        max_length=20, 
        choices=TransactionType.choices,
        db_index=True
    )
    status = models.CharField(
        max_length=20,
        choices=TransactionStatus.choices,
        default=TransactionStatus.PENDING,
        db_index=True
    )
    
    # Parties Involved
    sender = models.ForeignKey(
        User, 
        on_delete=models.PROTECT,  # PROTECT prevents accidental user deletion
        related_name='sent_transactions',
        null=True, blank=True  # Null for deposits from external sources
    )
    recipient = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='received_transactions',
        null=True, blank=True  # Null for withdrawals to external destinations
    )
    
    # Amount Information
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))]  # Minimum 1 cent
    )
    fee = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00')
    )
    currency = models.CharField(max_length=3, default='USD')
    
    # Description and Metadata
    description = models.TextField(blank=True)
    notes = models.TextField(blank=True)  # Internal notes
    metadata = models.JSONField(default=dict, blank=True)  # Flexible additional data
    
    # External References
    external_transaction_id = models.CharField(max_length=255, null=True, blank=True)
    bank_reference = models.CharField(max_length=255, null=True, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # IP and Device Info (for fraud detection)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    device_fingerprint = models.CharField(max_length=255, blank=True)
    
    class Meta:
        db_table = 'transactions'
        # Critical indexes for performance
        indexes = [
            models.Index(fields=['transaction_id']),
            models.Index(fields=['sender', 'created_at']),
            models.Index(fields=['recipient', 'created_at']),
            models.Index(fields=['transaction_type', 'status']),
            models.Index(fields=['created_at']), 
            models.Index(fields=['status', 'created_at']),  
        ]
        
        # Ensure data integrity
        constraints = [
            models.CheckConstraint(
                check=models.Q(amount__gt=0),
                name='positive_amount'
            ),
            models.CheckConstraint(
                check=models.Q(fee__gte=0),
                name='non_negative_fee'
            ),
        ]
    
    def __str__(self):
        return f"{self.transaction_type} - {self.amount} {self.currency} - {self.status}"
    
    @property
    def total_amount(self):
        """Total amount including fees"""
        return self.amount + self.fee
    
    def save(self, *args, **kwargs):
        # Auto-generate transaction ID if not provided
        if not self.transaction_id:
            from django.utils import timezone
            timestamp = timezone.now().strftime('%Y%m%d%H%M%S')
            self.transaction_id = f"TXN{timestamp}{str(self.id)[:8]}"
        super().save(*args, **kwargs)


class TransactionLimitLog(models.Model): 
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    date = models.DateField(db_index=True)
    daily_spent = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    monthly_spent = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    transaction_count = models.PositiveIntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'transaction_limits'
        unique_together = ['user', 'date']
        indexes = [
            models.Index(fields=['user', 'date']),
            models.Index(fields=['date']),
        ]
