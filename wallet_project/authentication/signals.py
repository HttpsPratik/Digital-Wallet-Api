from django.db.models.signals import post_save
from django.dispatch import receiver
from django.conf import settings

@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_user_wallet(sender, instance, created, **kwargs):
    """
    Automatically create a wallet when user is created.
    
    BUSINESS LOGIC:
    - Every user gets a wallet immediately upon registration
    - Wallet starts with $0 balance
    - User can add money once email is verified
    """
    if created:  # Only when user is first created
        from wallets.models import Wallet
        try:
            Wallet.objects.create(
                user=instance,
                is_active=True  # Active by default
            )
            print(f"Wallet created for user: {instance.email}")
        except Exception as e:
            print(f"Error creating wallet for {instance.email}: {str(e)}")

@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def update_wallet_permissions(sender, instance, **kwargs):
    """
    Update wallet permissions based on user verification status.
    """
    if hasattr(instance, 'wallet'):
        wallet = instance.wallet
        
        # Enable wallet features only for verified users
        if instance.is_verified and instance.is_wallet_enabled:
            wallet.is_active = True
            wallet.is_frozen = False
        elif not instance.is_active:
            wallet.is_frozen = True
        
        wallet.save()