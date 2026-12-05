"""Idempotent dev seed: 1 admin, 2 scrum masters, 1 user + active assignment.

Credentials come from env vars (see .env.example). Never run against
production — it refuses when DEBUG=False unless SEED_DEMO_ALLOW=1.
"""

import os

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import Role
from apps.mentoring.models import MentorProfile
from apps.mentoring.services import assign_mentor

User = get_user_model()

SEED_USERS = [
    {
        "env_prefix": "SEED_ADMIN",
        "role": Role.ADMIN,
        "is_staff": True,
        "is_superuser": True,
    },
    {"env_prefix": "SEED_MENTOR1", "role": Role.SCRUM_MASTER},
    {"env_prefix": "SEED_MENTOR2", "role": Role.SCRUM_MASTER},
    {"env_prefix": "SEED_USER", "role": Role.USER},
]


class Command(BaseCommand):
    help = "Seed demo data (admin, 2 scrum masters, 1 user) for local development."

    def handle(self, *args, **options):
        if not settings.DEBUG and os.environ.get("SEED_DEMO_ALLOW") != "1":
            raise CommandError(
                "Refusing to seed: DEBUG is off. Set SEED_DEMO_ALLOW=1 to override."
            )

        users = {}
        for spec in SEED_USERS:
            email = os.environ.get(f"{spec['env_prefix']}_EMAIL", "").strip().lower()
            password = os.environ.get(f"{spec['env_prefix']}_PASSWORD", "")
            if not email or not password:
                raise CommandError(
                    f"Missing {spec['env_prefix']}_EMAIL / {spec['env_prefix']}_PASSWORD"
                )
            user, created = User.objects.get_or_create(
                email=email,
                defaults={
                    "role": spec["role"],
                    "is_staff": spec.get("is_staff", False),
                    "is_superuser": spec.get("is_superuser", False),
                },
            )
            if created:
                user.set_password(password)
                user.save(update_fields=["password"])
            users[spec["env_prefix"]] = user
            self.stdout.write(f"{'created' if created else 'exists '} {spec['role']}: {email}")

        for prefix in ("SEED_MENTOR1", "SEED_MENTOR2"):
            MentorProfile.objects.get_or_create(user=users[prefix])

        learner = users["SEED_USER"]
        mentor = users["SEED_MENTOR1"]
        if learner.role != Role.USER or mentor.role != Role.SCRUM_MASTER:
            raise CommandError("Seed users have unexpected roles; aborting.")

        existing = learner.mentor_assignments.filter(ended_at__isnull=True).first()
        if existing and existing.mentor_id == mentor.id:
            self.stdout.write("Active assignment already exists; skipping.")
        else:
            assign_mentor(user=learner, mentor=mentor, reason="seed_demo")
            self.stdout.write(f"Assigned {learner.email} -> {mentor.email}")
