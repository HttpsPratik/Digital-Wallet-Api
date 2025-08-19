from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from . import views

urlpatterns = [
    # Authentication endpoints
    path('register/', views.RegisterView.as_view(), name='register'),
    path('login/', views.CustomTokenObtainPairView.as_view(), name='login'),
    path('logout/', views.LogoutView.as_view(), name='logout'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    
    # Profile management
    path('profile/', views.ProfileView.as_view(), name='profile'),
    
    # Password reset
    path('password/reset/request/', views.request_password_reset, name='password_reset_request'),
    path('password/reset/confirm/', views.reset_password, name='password_reset_confirm'),
    
    # Email verification
    path('email/verify/', views.verify_email, name='email_verify'),
]