"""Create a clearly-marked TEST notification for one learner.

Development/QA aid: verifies the whole in-app pipeline (DB record ->
API -> bell UI) without touching reminder preferences or producing what
looks like a real notification. The record is a normal Notification row
with type ``test`` — it flows through the same endpoints and UI.

Usage::

    python manage.py send_test_notification --email learner@ex.com
    python manage.py send_test_notification            # first active USER

Not a production feature: it bypasses no authorization (management
commands are trusted operator tooling) and never exposes data — it only
writes a row for the named recipient.
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.notifications.models import NotificationType
from apps.notifications.services import notify

User = get_user_model()


class Command(BaseCommand):
    help = "Create a marked test notification for a learner (dev/QA)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--email",
            default=None,
            help="Recipient email. Defaults to the first active USER account.",
        )

    def handle(self, *args, **options):
        email = options["email"]
        if email:
            user = User.objects.filter(email__iexact=email).first()
        else:
            user = User.objects.filter(role="USER", is_active=True).order_by(
                "email"
            ).first()
        if user is None:
            raise CommandError("No matching user found.")

        notification = notify(
            recipient=user,
            type=NotificationType.TEST,
            title="[TEST] Notification pipeline check",
            message=(
                "This is a test notification created by "
                "`manage.py send_test_notification`. If you can see it in "
                "the bell, the notification centre is working end to end."
            ),
            link="/settings",
            # Unique per invocation — every manual run creates a fresh row.
            dedupe_key=f"test-notification:{user.pk}:{timezone.now().isoformat()}",
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Test notification {notification.pk} -> user={user.pk}"
            )
        )
