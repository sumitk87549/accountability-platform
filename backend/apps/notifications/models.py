"""In-app notifications and learner reminder preferences.

Phase 1 is in-app only: no email/push channels. Notifications are private
to their recipient — mentors and admins never see a learner's
notification history through the API (AGENTS.md §6).
"""

from datetime import time

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from apps.core.models import BaseModel


def default_reminder_days() -> list[int]:
    """Monday–Saturday (ISO weekdays 0-5); Sunday off by default."""
    return [0, 1, 2, 3, 4, 5]


class NotificationType(models.TextChoices):
    ROADMAP_APPROVED = "roadmap_approved", _("Roadmap approved")
    FOLLOWUP_NOTE = "followup_note", _("Pace partner note")
    TASK_ASSIGNED = "task_assigned", _("Task added for you")
    TASK_DONE = "task_done", _("Task completed")
    REMINDER_CHECKIN = "reminder_checkin", _("Check-in reminder")
    REMINDER_TASK = "reminder_task", _("Task reminder")
    REMINDER_INACTIVITY = "reminder_inactivity", _("Inactivity reminder")
    # Dev-only: created by `manage.py send_test_notification`.
    TEST = "test", _("Test notification")


class Notification(BaseModel):
    """A single in-app notification for one recipient.

    `dedupe_key` makes event/retry paths idempotent: callers pass a stable
    key (e.g. ``followup:{note_id}``) and the (recipient, dedupe_key)
    partial unique constraint prevents duplicates. Blank keys are exempt.
    """

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    type = models.CharField(max_length=30, choices=NotificationType.choices)
    title = models.CharField(max_length=200)
    message = models.TextField()
    link = models.CharField(max_length=500, blank=True, default="")
    read_at = models.DateTimeField(null=True, blank=True)
    dedupe_key = models.CharField(max_length=120, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["recipient", "dedupe_key"],
                condition=~Q(dedupe_key=""),
                name="unique_notification_dedupe_per_recipient",
            ),
        ]
        indexes = [
            models.Index(fields=["recipient", "read_at"]),
            models.Index(fields=["recipient", "type", "-created_at"]),
        ]

    @property
    def is_read(self) -> bool:
        return self.read_at is not None

    def __str__(self):
        return f"Notification({self.recipient_id}: {self.type})"


class NotificationPreference(BaseModel):
    """A learner's reminder settings (one row per user, lazily created).

    `reminder_days` holds ISO weekdays (0=Monday .. 6=Sunday) as a JSON
    list — validated in the serializer. `timezone` is an IANA name used
    to evaluate "today" and the preferred local time in the reminder
    engine. `paused` suspends every reminder category at once.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_preference",
    )
    reminder_days = models.JSONField(default=default_reminder_days)
    reminder_time = models.TimeField(default=time(9, 0))
    reminder_timezone = models.CharField(max_length=64, default="Asia/Kolkata")
    checkin_enabled = models.BooleanField(default=True)
    task_enabled = models.BooleanField(default=True)
    inactivity_enabled = models.BooleanField(default=True)
    paused = models.BooleanField(default=False)

    class Meta:
        ordering = ["user__email"]

    def __str__(self):
        return f"NotificationPreference({self.user.email})"
