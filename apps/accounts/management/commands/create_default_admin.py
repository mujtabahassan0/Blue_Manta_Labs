import os

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand

from apps.accounts.models.admin_models import PlatformAdmins


class Command(BaseCommand):
    help = "Creates a default platform admin user if one does not exist."

    def handle(self, *args, **options):
        admin_email = os.getenv("ADMIN_EMAIL")
        admin_password = os.getenv("ADMIN_PASSWORD")
        admin_username = os.getenv("ADMIN_USERNAME")
        admin_first_name = os.getenv("ADMIN_FIRST_NAME")
        admin_last_name = os.getenv("ADMIN_LAST_NAME")
        admin_phone_number = os.getenv("ADMIN_PHONE_NUMBER")

        if not admin_email or not admin_password:
            self.stdout.write(
                self.style.WARNING(
                    "ADMIN_EMAIL and ADMIN_PASSWORD must be set in environment variables."
                )
            )
            return

        if PlatformAdmins.objects.exists():
            self.stdout.write(
                self.style.SUCCESS("A platform admin already exists. No action taken.")
            )
            return

        try:
            admin = PlatformAdmins.objects.create(
                email=admin_email,
                username=admin_username,
                password=make_password(admin_password),
                is_verified=True,
                is_active=True,
                first_name=admin_first_name,
                last_name=admin_last_name,
                phone_number=admin_phone_number,
            )
            self.stdout.write(
                self.style.SUCCESS(
                    f"Successfully created default platform admin: {admin.email}"
                )
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"Failed to create default platform admin: {e}")
            )
