from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.http import HttpResponse
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi

# Add a simple home view
def home_view(request):
    return HttpResponse("""
    <h1>Digital Wallet API</h1>
    <p>Welcome to the Digital Wallet API backend!</p>
    <ul>
        <li><a href="/admin/">Admin Panel</a></li>
        <li><a href="/swagger/">API Documentation (Swagger)</a></li>
        <li><a href="/redoc/">API Documentation (ReDoc)</a></li>
    </ul>
    <p><strong>Frontend:</strong> Open your wallet-demo.html file in a browser</p>
    """)

# Swagger setup
schema_view = get_schema_view(
    openapi.Info(
        title="Digital Wallet API",
        default_version='v1',
        description="A comprehensive digital wallet API",
    ),
    public=True,
    permission_classes=[permissions.AllowAny],
)

urlpatterns = [
    # Add home page
    path('', home_view, name='home'),
    
    # Admin
    path('admin/', admin.site.urls),
    
    # API endpoints
    path('api/auth/', include('authentication.urls')),
    path('api/wallets/', include('wallets.urls')),
    path('api/transactions/', include('transactions.urls')),
    path('api/payments/', include('payments.urls')),
    
    # API Documentation
    path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)