from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from wallets.models import Wallet
from django.db import transaction
from decimal import Decimal

User = get_user_model()

class Command(BaseCommand):
    help = 'Set up initial database data for development'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--create-test-users',
            action='store_true',
            help='Create test users with wallets',
        )
    
    def handle(self, *args, **options):
        """
        Set up initial database data.
        This is crucial for development and testing.
        """
        
        if options['create_test_users']:
            self.create_test_users()
        
        self.stdout.write(
            self.style.SUCCESS('Database setup completed successfully!')
        )
    
    def create_test_users(self):
        """Create test users with verified wallets"""
        
        test_users_data = [
            {
                'email': 'alice@example.com',
                'username': 'alice',
                'first_name': 'Alice',
                'last_name': 'Johnson',
                'phone_number': '+1234567890',
                'initial_balance': Decimal('1000.00')
            },
            {
                'email': 'bob@example.com', 
                'username': 'bob',
                'first_name': 'Bob',
                'last_name': 'Smith',
                'phone_number': '+1234567891',
                'initial_balance': Decimal('500.00')
            },
            {
                'email': 'charlie@example.com',
                'username': 'charlie', 
                'first_name': 'Charlie',
                'last_name': 'Brown',
                'phone_number': '+1234567892',
                'initial_balance': Decimal('750.00')
            }
        ]
        
        for user_data in test_users_data:
            try:
                with transaction.atomic():
                    # Create user
                    user, created = User.objects.get_or_create(
                        email=user_data['email'],
                        defaults={
                            'username': user_data['username'],
                            'first_name': user_data['first_name'],
                            'last_name': user_data['last_name'],
                            'phone_number': user_data['phone_number'],
                            'email_verified': True,  # Skip verification for test users
                            'phone_verified': True,
                            'is_wallet_enabled': True,
                        }
                    )
                    
                    if created:
                        user.set_password('testpassword123')  # Use strong password in production
                        user.save()
                        
                        # Create wallet with initial balance
                        wallet = Wallet.objects.create(
                            user=user,
                            balance=user_data['initial_balance']
                        )
                        
                        self.stdout.write(
                            self.style.SUCCESS(
                                f'Created user {user.email} with wallet balance ${wallet.balance}'
                            )
                        )
                    else:
                        self.stdout.write(
                            self.style.WARNING(f'User {user.email} already exists')
                        )
                        
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'Error creating user {user_data["email"]}: {str(e)}')
                )