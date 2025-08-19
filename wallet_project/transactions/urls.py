from django.urls import path
from . import views

urlpatterns = [
    path('transfer/', views.MoneyTransferView.as_view(), name='money_transfer'),
    path('history/', views.TransactionHistoryView.as_view(), name='transaction_history'),
]