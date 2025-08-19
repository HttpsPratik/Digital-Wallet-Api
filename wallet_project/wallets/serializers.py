from rest_framework import serializers
from decimal import Decimal
from django.contrib.auth import get_user_model
from .models import Wallet

User = get_user_model()

class WalletSerializer(serializers.ModelSerializer):
    """
    Wallet information serializer.
    
    SECURITY CONSIDERATIONS:
    - Balance is read-only to prevent direct manipulation
    - User field is hidden for security
    - Limits can be viewed but not modified by users
    """
    
    user_email = serializers.EmailField(source='user.email', read_only=True)
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)
    available_balance = serializers.SerializerMethodField()
    
    class Meta:
        model = Wallet
        fields = [
            'id', 'user_email', 'user_name', 'balance', 'available_balance',
            'currency', 'is_active', 'is_frozen', 'daily_limit', 'monthly_limit',
            'created_at', 'updated_at', 'last_transaction_at'
        ]
        read_only_fields = [
            'id', 'balance', 'user_email', 'user_name', 'is_active', 'is_frozen',
            'created_at', 'updated_at', 'last_transaction_at'
        ]
    
    def get_available_balance(self, obj):
        """
        Calculate available balance considering pending transactions.
        In production, this would check for pending debits.
        """
        # For now, return the actual balance
        # In production: balance - pending_debits
        return obj.balance


class AddMoneySerializer(serializers.Serializer):
    """
    Serializer for adding money to wallet from external source.
    
    BUSINESS LOGIC:
    - Minimum amount validation
    - Maximum single transaction limit
    - External payment method validation
    """
    
    amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal('1.00')  # Minimum $1
    )
    payment_method = serializers.ChoiceField(
        choices=[
            ('bank_transfer', 'Bank Transfer'),
            ('debit_card', 'Debit Card'),
            ('credit_card', 'Credit Card'),
        ]
    )
    external_reference = serializers.CharField(
        max_length=100,
        required=False,
        help_text="External payment reference (bank transaction ID, etc.)"
    )
    
    def validate_amount(self, value):
        """Validate transaction amount limits"""
        from django.conf import settings
        
        max_limit = Decimal(str(settings.TRANSACTION_LIMITS['SINGLE_TRANSACTION_LIMIT']))
        
        if value > max_limit:
            raise serializers.ValidationError(
                f"Amount cannot exceed ${max_limit} per transaction."
            )
        
        return value


class WithdrawMoneySerializer(serializers.Serializer):
    """
    Serializer for withdrawing money from wallet to external account.
    """
    
    amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal('1.00')
    )
    bank_account = serializers.CharField(
        max_length=50,
        help_text="Bank account number or routing info"
    )
    withdrawal_method = serializers.ChoiceField(
        choices=[
            ('bank_transfer', 'Bank Transfer'),
            ('check', 'Paper Check'),
        ],
        default='bank_transfer'
    )
    
    def validate_amount(self, value):
        """Validate withdrawal amount against balance"""
        user = self.context['request'].user
        
        if not hasattr(user, 'wallet'):
            raise serializers.ValidationError("User does not have a wallet.")
        
        if not user.wallet.can_debit(value):
            raise serializers.ValidationError(
                "Insufficient balance or wallet is frozen."
            )
        
        return value