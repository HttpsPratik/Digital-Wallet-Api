from django.urls import path
from . import views

urlpatterns = [
    path('', views.WalletDetailView.as_view(), name='wallet_detail'),
    path('add-money/', views.AddMoneyView.as_view(), name='add_money'),
    path('withdraw/', views.WithdrawMoneyView.as_view(), name='withdraw_money'),
    path('limits/', views.wallet_limits, name='wallet_limits'),
]
