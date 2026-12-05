"""Business rules for notifications. Views and the reminder engine stay thin."""

from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Notification, NotificationPreference, NotificationType


def notify(
    *,
    recipient,
    type: str,
    title: str,
    message: str,
    link: str = "",
    dedupe_key: str = "",
) -> Notification | None:
    """Create an in-app notification, idempotently.

    When `dedupe_key` is given, a second call with the same
    (recipient, dedupe_key) returns the existing row instead of creating a
    duplicate — safe for retried requests and repeated command runs.
    Returns None only if a concurrent insert raced and lost; callers never
    need to handle that specially.
    """
    if dedupe_key:
        existing = Notification.objects.filter(
            recipient=recipient, dedupe_key=dedupe_key
        ).first()
        if existing is not None:
            return existing
    try:
        # Nested atomic -> savepoint so an IntegrityError from the dedupe
        # constraint doesn't poison a caller's outer transaction.
        with transaction.atomic():
            return Notification.objects.create(
                recipient=recipient,
                type=type,
                title=title[:200],
                message=message,
                link=link,
                dedupe_key=dedupe_key,
            )
    except IntegrityError:
        if dedupe_key:
            return Notification.objects.filter(
                recipient=recipient, dedupe_key=dedupe_key
            ).first()
        raise


def mark_read(*, notification: Notification) -> Notification:
    """Idempotent: re-marking an already-read notification is a no-op."""
    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at", "updated_at"])
    return notification


def mark_all_read(*, recipient) -> int:
    """Mark every unread notification for `recipient` as read."""
    return Notification.objects.filter(
        recipient=recipient, read_at__isnull=True
    ).update(read_at=timezone.now(), updated_at=timezone.now())


def preferences_for(user) -> NotificationPreference:
    """The user's reminder preferences, creating safe defaults on first use."""
    pref, _ = NotificationPreference.objects.get_or_create(user=user)
    return pref


def update_preferences(*, user, data: dict) -> NotificationPreference:
    """Apply validated preference fields (serializer output)."""
    pref = preferences_for(user)
    for field, value in data.items():
        setattr(pref, field, value)
    pref.save()
    return pref


# Reminder category -> (enabled flag, notification type).
REMINDER_CATEGORIES = {
    "checkin": ("checkin_enabled", NotificationType.REMINDER_CHECKIN),
    "task": ("task_enabled", NotificationType.REMINDER_TASK),
    "inactivity": ("inactivity_enabled", NotificationType.REMINDER_INACTIVITY),
}
