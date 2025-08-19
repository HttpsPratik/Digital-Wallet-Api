from rest_framework import status, permissions
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import transaction
from django.core.cache import cache
from decimal import Decimal
from .models import Wallet
from .serializers import WalletSerializer, AddMoneySerializer
from transactions.models import Transaction, TransactionType, TransactionStatus

class WalletDetailView(APIView):
    """Get wallet - auto-create if missing"""
    
    permission_classes = [permissions.IsAuthenticated]  
    
    def get(self, request):
        """Get wallet details"""
        try:
            wallet = request.user.wallet
        except Wallet.DoesNotExist:
            # Auto-create wallet
            wallet = Wallet.objects.create(
                user=request.user,
                balance=Decimal('100.00'),  # Demo money
                is_active=True
            )
            
            # Auto-verify user
            request.user.email_verified = True
            request.user.phone_verified = True
            request.user.is_wallet_enabled = True
            request.user.save()
        
        serializer = WalletSerializer(wallet)
        return Response(serializer.data)

class AddMoneyView(APIView):
    """Add money to wallet"""
    
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request):
        """Add money to wallet"""
        try:
            # Ensure wallet exists
            try:
                wallet = request.user.wallet
            except Wallet.DoesNotExist:
                wallet = Wallet.objects.create(
                    user=request.user,
                    balance=Decimal('0.00'),
                    is_active=True
                )
            
            amount = Decimal(str(request.data.get('amount', '0')))
            
            if amount <= 0:
                return Response({'error': 'Amount must be greater than 0'}, status=400)
            
            # Update balance
            wallet.balance += amount
            wallet.save()
            
            # Create transaction record
            Transaction.objects.create(
                transaction_type=TransactionType.DEPOSIT,
                recipient=request.user,
                amount=amount,
                status=TransactionStatus.COMPLETED,
                description=f"Added money via {request.data.get('payment_method', 'bank_transfer')}"
            )
            
            return Response({
                'message': 'Money added successfully',
                'amount_added': float(amount),
                'new_balance': float(wallet.balance)
            })
            
        except Exception as e:
            return Response({'error': str(e)}, status=500)