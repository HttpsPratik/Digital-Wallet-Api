from rest_framework import status, permissions
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import transaction
from django.core.cache import cache
from django.contrib.auth import get_user_model
from decimal import Decimal
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

from .models import Transaction, TransactionType, TransactionStatus
from .serializers import MoneyTransferSerializer, TransactionHistorySerializer
from wallets.models import Wallet

User = get_user_model()

class MoneyTransferView(APIView):
   
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request):
        """Transfer money to another user"""
        try:
            # Auto-verify user and create wallet if needed
            self.ensure_user_ready(request.user)
            
            # Get data from request
            recipient_email = request.data.get('recipient_email')
            amount = Decimal(str(request.data.get('amount', '0')))
            description = request.data.get('description', '')
            
            # Basic validation
            if not recipient_email:
                return Response({'error': 'Recipient email is required'}, status=400)
            
            if amount <= 0:
                return Response({'error': 'Amount must be greater than 0'}, status=400)
            
            if amount > 5000:  # Max transaction limit
                return Response({'error': 'Amount exceeds maximum limit of $5000'}, status=400)
            
            # Get recipient
            try:
                recipient = User.objects.get(email=recipient_email)
                self.ensure_user_ready(recipient)
            except User.DoesNotExist:
                return Response({'error': 'Recipient not found'}, status=404)
            
            # Can't send to yourself
            if request.user == recipient:
                return Response({'error': 'Cannot transfer money to yourself'}, status=400)
            
            # Calculate fee
            fee = self.calculate_fee(amount)
            total_debit = amount + fee
            
            # Process transfer
            with transaction.atomic():
                # Get wallets with locks
                sender_wallet = Wallet.objects.select_for_update().get(user=request.user)
                recipient_wallet = Wallet.objects.select_for_update().get(user=recipient)
                
                # Check balance
                if sender_wallet.balance < total_debit:
                    return Response({
                        'error': f'Insufficient balance. Required: ${total_debit} (${amount} + ${fee} fee)',
                        'required': float(total_debit),
                        'current_balance': float(sender_wallet.balance)
                    }, status=400)
                
                # Create transaction
                transfer_tx = Transaction.objects.create(
                    transaction_type=TransactionType.TRANSFER,
                    sender=request.user,
                    recipient=recipient,
                    amount=amount,
                    fee=fee,
                    status=TransactionStatus.COMPLETED,
                    description=description or f"Transfer to {recipient.get_full_name() or recipient.email}",
                    ip_address=self.get_client_ip(request)
                )
                
                # Update balances
                sender_wallet.balance -= total_debit
                recipient_wallet.balance += amount
                sender_wallet.save()
                recipient_wallet.save()
                
                # Clear cache
                cache.delete(f"wallet_balance_{request.user.id}")
                cache.delete(f"wallet_balance_{recipient.id}")
                
                return Response({
                    'message': 'Transfer completed successfully',
                    'transaction_id': transfer_tx.transaction_id,
                    'recipient_name': recipient.get_full_name() or recipient.email,
                    'amount_sent': float(amount),
                    'fee_charged': float(fee),
                    'new_balance': float(sender_wallet.balance)
                })
        
        except Exception as e:
            return Response({
                'error': 'Transfer failed',
                'details': str(e)
            }, status=500)
    
    def ensure_user_ready(self, user):
        """Ensure user is ready for wallet operations"""
        # Auto-verify user
        if not user.email_verified or not user.phone_verified or not user.is_wallet_enabled:
            user.email_verified = True
            user.phone_verified = True
            user.is_wallet_enabled = True
            user.save()
        
        # Auto-create wallet if missing
        if not hasattr(user, 'wallet'):
            Wallet.objects.create(
                user=user,
                balance=Decimal('100.00'),  # Demo money
                is_active=True
            )
    
    def calculate_fee(self, amount):
        """Calculate transfer fee"""
        fee = amount * Decimal('0.01')  # 1%
        return min(max(fee, Decimal('0.50')), Decimal('25.00'))  # Min $0.50, Max $25
    
    def get_client_ip(self, request):
        """Get client IP"""
        return request.META.get('REMOTE_ADDR', '127.0.0.1')