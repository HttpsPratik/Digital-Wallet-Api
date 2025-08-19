from django.urls import path
from . import views

urlpatterns = [
    path('qr/create/', views.CreateQRPaymentView.as_view(), name='create_qr_payment'),
    path('qr/pay/', views.PayQRCodeView.as_view(), name='pay_qr_code'),
    path('qr/list/', views.QRPaymentListView.as_view(), name='qr_payment_list'),
    path('qr/<str:qr_code>/', views.qr_payment_detail, name='qr_payment_detail'),
]