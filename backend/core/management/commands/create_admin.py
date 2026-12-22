from django.core.management.base import BaseCommand, CommandError

from core.models import AdminProfile, AccountStatus, Role, User


class Command(BaseCommand):
    help = "Create an Admin account (admins have no public registration)."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--password", required=True)
        parser.add_argument("--name", default="Administrator")
        parser.add_argument("--phone", default="9999999999")

    def handle(self, *args, **o):
        if User.objects.filter(email__iexact=o["email"]).exists():
            raise CommandError("A user with this email already exists.")
        User.objects.create_superuser(o["email"], o["password"], full_name=o["name"], phone=o["phone"])
        self.stdout.write(self.style.SUCCESS(f"Admin {o['email']} created."))
