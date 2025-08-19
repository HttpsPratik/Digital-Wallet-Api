from rest_framework import serializers
from decimal import Decimal
from django.contrib.auth import get_user_model
from .models import QRPayment
from transactions.models import Transaction

User = get_user_model()

class QRPaymentCreateSerializer(serializers.ModelSerializer):
    """
    Serializer for creating QR payment requests.
    
    BUSINESS USE CASE:
    - Merchants can generate QR codes for customers to scan
    - Users can create payment requests for splitting bills
    - Event organizers can collect payments via QR codes
    """
    
    amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal('0.01'),
        help_text="Amount to request (minimum $0.01)"
    )
    description = serializers.CharField(
        max_length=255,
        required=False,
        help_text="Description for the payment request"
    )
    expires_in_hours = serializers.IntegerField(
        min_value=1,
        max_value=72,
        default=24,
        help_text="QR code expiration time in hours (1-72)"
    )
    is_single_use = serializers.BooleanField(
        default=True,
        help_text="Whether QR code can only be used once"
    )
    
    class Meta:
        model = QRPayment
        fields = ['amount', 'description', 'expires_in_hours', 'is_single_use']
    
    def validate_amount(self, value):
        """Validate payment amount"""
        from django.conf import settings
        
        max_limit = Decimal(str(settings.TRANSACTION_LIMITS['SINGLE_TRANSACTION_LIMIT']))
        if value > max_limit:
            raise serializers.ValidationError(
                f"Amount cannot exceed ${max_limit} per transaction."
            )
        
        return value


class QRPaymentDetailSerializer(serializers.ModelSerializer):
    """
    Serializer for QR payment display with all details.
    """
    
    merchant_name = serializers.CharField(source='merchant.get_full_name', read_only=True)
    merchant_email = serializers.EmailField(source='merchant.email', read_only=True)
    formatted_amount = serializers.SerializerMethodField()
    is_expired = serializers.ReadOnlyField()
    is_usable = serializers.ReadOnlyField()
    qr_code_url = serializers.SerializerMethodField()
    
    class Meta:
        model = QRPayment
        fields = [
            'id', 'qr_code', 'merchant_name', 'merchant_email', 
            'amount', 'formatted_amount', 'currency', 'description',
            'is_active', 'is_single_use', 'is_expired', 'is_usable',
            'qr_code_url', 'expires_at', 'created_at', 'completed_at'
        ]
    
    def get_formatted_amount(self, obj):
        """Format amount with currency symbol"""
        return f"${obj.amount}"
    
    def get_qr_code_url(self, obj):
        """Get URL for QR code image if available"""
        if obj.qr_image:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.qr_image.url)
        return None


class PayQRSerializer(serializers.Serializer):
    """
    Serializer for paying a QR code.
    """
    
    qr_code = serializers.CharField(
        max_length=255,
        help_text="QR code string to pay"
    )
    notes = serializers.CharField(
        max_length=500,
        required=False,
        help_text="Optional payment notes"
    )
    
    def validate_qr_code(self, value):
        """Validate QR code exists and is usable"""
        try:
            qr_payment = QRPayment.objects.get(qr_code=value)
        except QRPayment.DoesNotExist:
            raise serializers.ValidationError("Invalid QR code.")
        
        if not qr_payment.is_usable:
            if qr_payment.is_expired:
                raise serializers.ValidationError("QR code has expired.")
            elif qr_payment.completed_transaction:
                raise serializers.ValidationError("QR code has already been used.")
            else:
                raise serializers.ValidationError("QR code is not active.")
        
        # Can't pay your own QR code
        request = self.context.get('request')
        if request and request.user == qr_payment.merchant:
            raise serializers.ValidationError("Cannot pay your own QR code.")
        
        return value