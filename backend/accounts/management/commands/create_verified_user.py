from __future__ import annotations

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Create or update a verified local test user for BioPortal development."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--password", required=True)
        parser.add_argument("--full-name", default="Local Test User")
        parser.add_argument("--lab-role", default="Perera Lab")
        parser.add_argument("--staff", action="store_true")

    def handle(self, *args, **options):
        if len(options["password"]) < 10:
            raise CommandError("Password must be at least 10 characters.")

        User = get_user_model()
        user, created = User.objects.get_or_create(
            email=options["email"],
            defaults={
                "full_name": options["full_name"],
                "lab_role": options["lab_role"],
                "is_active": True,
                "is_email_verified": True,
                "is_staff": options["staff"],
            },
        )
        user.full_name = options["full_name"]
        user.lab_role = options["lab_role"]
        user.is_active = True
        user.is_email_verified = True
        user.is_staff = user.is_staff or options["staff"]
        user.set_password(options["password"])
        user.save()

        action = "Created" if created else "Updated"
        self.stdout.write(self.style.SUCCESS(f"{action} verified user {user.email}"))
