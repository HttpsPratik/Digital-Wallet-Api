from rest_framework import serializers
from django.contrib.auth import get_user_model
from decimal import Decimal
from .models import Transaction, TransactionType, TransactionStatus

User = get_user_model()

class MoneyTransferSerializer(serializers.Serializer):
    """
    Serializer for peer-to-peer money transfers.
    
    CRITICAL VALIDATION:
    - Recipient exists and has active wallet
    - Sufficient balance in sender's wallet
    - Amount within transaction limits
    - Transfer description for audit trail
    """
    
    recipient_email = serializers.EmailField(
        help_text="Email address of the recipient"
    )
    amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal('0.01'),  # Minimum 1 cent
        help_text="Amount to transfer (minimum $0.01)"
    )
    description = serializers.CharField(
        max_length=255,
        required=False,
        help_text="Optional description for the transfer"
    )
    notes = serializers.CharField(
        max_length=500,
        required=False,
        help_text="Private notes (only visible to sender)"
    )
    
    def validate_recipient_email(self, value):
        """Validate recipient exists and can receive money"""
        try:
            user = User.objects.get(email=value.lower())
        except User.DoesNotExist:
            raise serializers.ValidationError("Recipient not found.")
        
        # Check if recipient has an active wallet
        if not hasattr(user, 'wallet'):
            raise serializers.ValidationError("Recipient does not have a wallet.")
        
        if not user.wallet.is_active or user.wallet.is_frozen:
            raise serializers.ValidationError("Recipient's wallet is not active.")
        
        # Can't send money to yourself
        request = self.context.get('request')
        if request and request.user.email == value.lower():
            raise serializers.ValidationError("Cannot transfer money to yourself.")
        
        return value.lower()
    
    def validate_amount(self, value):
        """Validate transfer amount against limits and balance"""
        from django.conf import settings
        
        # Check single transaction limit
        max_limit = Decimal(str(settings.TRANSACTION_LIMITS['SINGLE_TRANSACTION_LIMIT']))
        if value > max_limit:
            raise serializers.ValidationError(
                f"Amount exceeds maximum transaction limit of ${max_limit}."
            )
        
        # Check sender's balance (if request context available)
        request = self.context.get('request')
        if request and request.user:
            try:
                sender_wallet = request.user.wallet
                if not sender_wallet.can_debit(value):
                    raise serializers.ValidationError(
                        "Insufficient balance or wallet is frozen."
                    )
            except AttributeError:
                raise serializers.ValidationError("Sender does not have a wallet.")
        
        return value
    
    def validate(self, attrs):
        """Cross-field validation"""
        # Additional business rules can be added here
        return attrs


class TransactionHistorySerializer(serializers.ModelSerializer):
    """
    Serializer for transaction history display.
    
    PRIVACY CONSIDERATIONS:
    - Show different information based on user's relationship to transaction
    - Hide sensitive information from unauthorized users
    - Format amounts and dates for display
    """
    
    sender_name = serializers.SerializerMethodField()
    recipient_name = serializers.SerializerMethodField()
    transaction_type_display = serializers.CharField(
        source='get_transaction_type_display', 
        read_only=True
    )
    status_display = serializers.CharField(
        source='get_status_display', 
        read_only=True
    )
    formatted_amount = serializers.SerializerMethodField()
    is_sender = serializers.SerializerMethodField()
    is_recipient = serializers.SerializerMethodField()
    
    class Meta:
        model = Transaction
        fields = [
            'id', 'transaction_id', 'transaction_type', 'transaction_type_display',
            'status', 'status_display', 'amount', 'formatted_amount', 'fee',
            'currency', 'description', 'sender_name', 'recipient_name',
            'is_sender', 'is_recipient', 'created_at', 'completed_at'
        ]
    
    def get_sender_name(self, obj):
        """Get sender's display name with privacy protection"""
        request_user = self.context.get('request').user
        
        if obj.sender:
            if obj.sender == request_user or obj.recipient == request_user:
                return obj.sender.get_full_name() or obj.sender.email
            else:
                # Privacy: Don't show full details to unrelated users
                return "Hidden"
        return "External Source"
    
    def get_recipient_name(self, obj):
        """Get recipient's display name with privacy protection"""
        request_user = self.context.get('request').user
        
        if obj.recipient:
            if obj.sender == request_user or obj.recipient == request_user:
                return obj.recipient.get_full_name() or obj.recipient.email
            else:
                return "Hidden"
        return "External Destination"
    
    def get_formatted_amount(self, obj):
        """Format amount with currency symbol"""
        return f"${obj.amount}"
    
    def get_is_sender(self, obj):
        """Check if current user is the sender"""
        request_user = self.context.get('request').user
        return obj.sender == request_user
    
    def get_is_recipient(self, obj):
        """Check if current user is the recipient"""
        request_user = self.context.get('request').user
        return obj.recipient == request_user
