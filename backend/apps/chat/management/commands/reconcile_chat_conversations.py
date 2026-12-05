"""Reconcile chat conversations for existing active mentor assignments.

Creates a Conversation for each active MentorAssignment that lacks one.
Idempotent: never creates duplicate active conversations, never touches
ended historical conversations, never modifies existing assignments.

Usage:
    python manage.py reconcile_chat_conversations [--dry-run]
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.chat.services import start_or_get_conversation
from apps.mentoring.models import MentorAssignment


class Command(BaseCommand):
    help = (
        "Create chat conversations for active mentor assignments that lack "
        "one. Idempotent and safe to re-run."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report what would be done without making changes.",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        if dry_run:
            self.stdout.write(self.style.WARNING("DRY RUN — no changes will be made."))

        active_assignments = (
            MentorAssignment.objects.filter(ended_at__isnull=True)
            .select_related("user", "mentor")
            .order_by("user_id", "-started_at")
        )

        checked = 0
        created = 0
        skipped = 0

        for assignment in active_assignments:
            checked += 1
            user = assignment.user
            pace_partner = assignment.mentor

            # Check whether an active conversation already exists for this pair.
            from apps.chat.models import Conversation

            existing_active = Conversation.objects.filter(
                user=user, pace_partner=pace_partner, ended_at__isnull=True
            ).exists()
            # Also check reverse direction (pace_partner as user, user as pace_partner)
            # — defensive; conversations are always created with learner as `user`.
            if not existing_active:
                existing_active = Conversation.objects.filter(
                    user=pace_partner, pace_partner=user, ended_at__isnull=True
                ).exists()

            if existing_active:
                skipped += 1
                self.stdout.write(
                    f"  SKIP user={user.email} mentor={pace_partner.email}: "
                    "active conversation already exists"
                )
                continue

            if dry_run:
                self.stdout.write(
                    f"  WOULD CREATE user={user.email} mentor={pace_partner.email}"
                )
                created += 1
                continue

            try:
                with transaction.atomic():
                    start_or_get_conversation(user=user, pace_partner=pace_partner)
                created += 1
                self.stdout.write(
                    f"  CREATED user={user.email} mentor={pace_partner.email}"
                )
            except Exception as exc:  # noqa: BLE001 — report and continue
                self.stderr.write(
                    f"  ERROR user={user.email} mentor={pace_partner.email}: {exc}"
                )

        self.stdout.write(self.style.SUCCESS(f"\nChecked {checked} active assignments."))
        if dry_run:
            self.stdout.write(
                self.style.WARNING(f"Would create {created} conversation(s), skip {skipped}.")
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Created {created} conversation(s), skipped {skipped}."
                )
            )