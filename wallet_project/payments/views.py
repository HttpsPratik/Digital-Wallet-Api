from django.conf import settings

from rest_framework import status, permissions
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from django.db import transaction
from django.core.cache import cache
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
from decimal import Decimal
import uuid
import qrcode
from io import BytesIO
from django.core.files import File
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

from .models import QRPayment
from .serializers import (
    QRPaymentCreateSerializer, 
    QRPaymentDetailSerializer,
    PayQRSerializer
)
from authentication.permissions import IsVerifiedUser, IsWalletEnabled
from transactions.models import Transaction, TransactionType, TransactionStatus
from wallets.models import Wallet

User = get_user_model()

class CreateQRPaymentView(APIView):
    """
    Create a QR payment request.
    
    BUSINESS FLOW:
    1. Merchant/User creates payment request with amount
    2. System generates unique QR code
    3. QR code image is generated and stored
    4. QR code can be displayed/shared for payments
    5. Other users scan and pay the QR code
    """
    
    permission_classes = [permissions.IsAuthenticated, IsWalletEnabled]
    
    @swagger_auto_schema(
        request_body=QRPaymentCreateSerializer,
        responses={
            201: QRPaymentDetailSerializer,
            400: 'Bad Request - Validation errors'
        }
    )
    def post(self, request):
        """Create a new QR payment request"""
        serializer = QRPaymentCreateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        amount = serializer.validated_data['amount']
        description = serializer.validated_data.get('description', '')
        expires_in_hours = serializer.validated_data['expires_in_hours']
        is_single_use = serializer.validated_data['is_single_use']
        
        try:
            # Generate unique QR code
            qr_code_string = self.generate_qr_code_string()
            
            # Calculate expiration time
            expires_at = timezone.now() + timedelta(hours=expires_in_hours)
            
            # Create QR payment record
            qr_payment = QRPayment.objects.create(
                qr_code=qr_code_string,
                merchant=request.user,
                amount=amount,
                description=description,
                is_single_use=is_single_use,
                expires_at=expires_at
            )
            
            # Generate QR code image
            qr_image = self.generate_qr_image(qr_code_string, qr_payment)
            if qr_image:
                qr_payment.qr_image = qr_image
                qr_payment.save()
            
            # Serialize response
            serializer = QRPaymentDetailSerializer(
                qr_payment,
                context={'request': request}
            )
            
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        
        except Exception as e:
            return Response({
                'error': 'Failed to create QR payment request.',
                'details': str(e) if settings.DEBUG else 'Please try again.'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def generate_qr_code_string(self):
        """Generate unique QR code string"""
        return f"WALLET_PAY_{uuid.uuid4().hex[:16].upper()}"
    
    def generate_qr_image(self, qr_data, qr_payment):
        """Generate QR code image"""
        try:
            # Create QR code
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            
            # Add payment data to QR code
            payment_data = {
                'qr_code': qr_data,
                'amount': str(qr_payment.amount),
                'merchant': qr_payment.merchant.email,
                'description': qr_payment.description
            }
            
            qr.add_data(str(payment_data))
            qr.make(fit=True)
            
            # Create image
            img = qr.make_image(fill_color="black", back_color="white")
            
            # Save to file
            buffer = BytesIO()
            img.save(buffer, format='PNG')
            buffer.seek(0)
            
            filename = f"qr_{qr_payment.id}.png"
            return File(buffer, name=filename)
        
        except Exception as e:
            print(f"Error generating QR image: {e}")
            return None


class PayQRCodeView(APIView):
    """
    Pay a QR code payment request.
    
    PAYMENT FLOW:
    1. User scans QR code and submits payment
    2. System validates QR code and user balance
    3. Money is transferred from payer to merchant
    4. QR code is marked as used (if single-use)
    5. Both parties receive confirmation
    """
    
    permission_classes = [permissions.IsAuthenticated, IsWalletEnabled]
    
    @swagger_auto_schema(
        request_body=PayQRSerializer,
        responses={
            200: openapi.Response('Payment successful'),
            400: 'Bad Request - Validation errors',
            404: 'QR code not found'
        }
    )
    def post(self, request):
        """Pay a QR code"""
        serializer = PayQRSerializer(
            data=request.data,
            context={'request': request}
        )
        
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        qr_code = serializer.validated_data['qr_code']
        notes = serializer.validated_data.get('notes', '')
        
        try:
            # Get QR payment with lock
            with transaction.atomic():
                qr_payment = QRPayment.objects.select_for_update().get(
                    qr_code=qr_code
                )
                
                # Final validation
                if not qr_payment.is_usable:
                    return Response({
                        'error': 'QR code is no longer usable.'
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                # Get wallets with locks
                payer_wallet = Wallet.objects.select_for_update().get(
                    user=request.user
                )
                merchant_wallet = Wallet.objects.select_for_update().get(
                    user=qr_payment.merchant
                )
                
                # Check payer balance
                if not payer_wallet.can_debit(qr_payment.amount):
                    return Response({
                        'error': 'Insufficient balance to complete payment.',
                        'required_amount': qr_payment.amount,
                        'current_balance': payer_wallet.balance
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                # Create payment transaction
                payment_transaction = Transaction.objects.create(
                    transaction_type=TransactionType.PAYMENT,
                    sender=request.user,
                    recipient=qr_payment.merchant,
                    amount=qr_payment.amount,
                    status=TransactionStatus.PROCESSING,
                    description=f"QR Payment: {qr_payment.description or 'QR Code Payment'}",
                    notes=notes,
                    metadata={'qr_payment_id': str(qr_payment.id)},
                    ip_address=self.get_client_ip(request),
                    user_agent=request.META.get('HTTP_USER_AGENT', '')
                )
                
                # Update balances
                payer_wallet.balance -= qr_payment.amount
                merchant_wallet.balance += qr_payment.amount
                
                # Save wallets
                payer_wallet.save()
                merchant_wallet.save()
                
                # Mark transaction as completed
                payment_transaction.status = TransactionStatus.COMPLETED
                payment_transaction.save()
                
                # Update QR payment
                qr_payment.completed_transaction = payment_transaction
                qr_payment.completed_at = timezone.now()
                
                # Deactivate if single-use
                if qr_payment.is_single_use:
                    qr_payment.is_active = False
                
                qr_payment.save()
                
                # Clear cached balances
                cache.delete(f"wallet_balance_{request.user.id}")
                cache.delete(f"wallet_balance_{qr_payment.merchant.id}")
                
                return Response({
                    'message': 'Payment completed successfully',
                    'transaction_id': payment_transaction.transaction_id,
                    'merchant': {
                        'name': qr_payment.merchant.get_full_name() or qr_payment.merchant.email,
                        'email': qr_payment.merchant.email
                    },
                    'amount_paid': qr_payment.amount,
                    'description': qr_payment.description,
                    'new_balance': payer_wallet.balance,
                    'timestamp': payment_transaction.created_at
                }, status=status.HTTP_200_OK)
        
        except QRPayment.DoesNotExist:
            return Response({
                'error': 'QR code not found.'
            }, status=status.HTTP_404_NOT_FOUND)
        
        except Wallet.DoesNotExist:
            return Response({
                'error': 'Wallet not found for payer or merchant.'
            }, status=status.HTTP_404_NOT_FOUND)
        
        except Exception as e:
            return Response({
                'error': 'An error occurred while processing payment.',
                'details': str(e) if settings.DEBUG else 'Please try again.'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def get_client_ip(self, request):
        """Get client IP address"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class QRPaymentListView(APIView):
    """
    List user's QR payment requests (both created and paid).
    """
    
    permission_classes = [permissions.IsAuthenticated, IsWalletEnabled]
    
    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter('type', openapi.IN_QUERY, description="Filter: 'created' or 'paid'", type=openapi.TYPE_STRING),
            openapi.Parameter('status', openapi.IN_QUERY, description="Filter by status: 'active', 'expired', 'completed'", type=openapi.TYPE_STRING),
        ],
        responses={200: QRPaymentDetailSerializer(many=True)}
    )
    def get(self, request):
        """Get user's QR payments"""
        
        # Base queryset
        queryset = QRPayment.objects.filter(merchant=request.user)
        
        # Apply filters
        filter_type = request.query_params.get('type')
        if filter_type == 'created':
            queryset = queryset.filter(merchant=request.user)
        elif filter_type == 'paid':
            # QR codes this user has paid (through transactions)
            paid_qr_ids = Transaction.objects.filter(
                sender=request.user,
                transaction_type=TransactionType.PAYMENT,
                metadata__qr_payment_id__isnull=False
            ).values_list('metadata__qr_payment_id', flat=True)
            queryset = QRPayment.objects.filter(id__in=paid_qr_ids)
        
        status_filter = request.query_params.get('status')
        if status_filter == 'active':
            queryset = queryset.filter(is_active=True, expires_at__gt=timezone.now())
        elif status_filter == 'expired':
            queryset = queryset.filter(expires_at__lte=timezone.now())
        elif status_filter == 'completed':
            queryset = queryset.filter(completed_transaction__isnull=False)
        
        # Order by creation date
        queryset = queryset.order_by('-created_at')
        
        serializer = QRPaymentDetailSerializer(
            queryset,
            many=True,
            context={'request': request}
        )
        
        return Response(serializer.data)


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def qr_payment_detail(request, qr_code):
    """
    Get QR payment details for scanning/preview.
    Anyone can view QR payment details to see what they're paying for.
    """
    
    try:
        qr_payment = QRPayment.objects.get(qr_code=qr_code)
        
        # Basic info for potential payers
        return Response({
            'qr_code': qr_payment.qr_code,
            'merchant_name': qr_payment.merchant.get_full_name() or qr_payment.merchant.email,
            'amount': qr_payment.amount,
            'formatted_amount': f"${qr_payment.amount}",
            'currency': qr_payment.currency,
            'description': qr_payment.description,
            'is_usable': qr_payment.is_usable,
            'is_expired': qr_payment.is_expired,
            'expires_at': qr_payment.expires_at,
            'created_at': qr_payment.created_at
        })
    
    except QRPayment.DoesNotExist:
        return Response({
            'error': 'QR code not found.'
        }, status=status.HTTP_404_NOT_FOUND)
