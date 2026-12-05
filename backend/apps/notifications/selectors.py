"""Read queries for notifications. Always scoped to the requesting user."""

from django.db.models import Count, QuerySet

from .models import Notification, NotificationPreference


def notifications_for_user(user, *, unread_only: bool = False) -> QuerySet:
    """The user's own notifications, newest first."""
    qs = Notification.objects.filter(recipient=user)
    if unread_only:
        qs = qs.filter(read_at__isnull=True)
    return qs


def unread_count_for_user(user) -> int:
    return Notification.objects.filter(recipient=user, read_at__isnull=True).count()


def unread_counts_for_users(user_ids) -> dict:
    """Bulk unread counts keyed by user id (for admin/mentor list views)."""
    rows = (
        Notification.objects.filter(recipient_id__in=user_ids, read_at__isnull=True)
        .values("recipient_id")
        .annotate(count=Count("id"))
    )
    return {row["recipient_id"]: row["count"] for row in rows}


def notification_for_user(user, notification_id) -> Notification | None:
    """A single notification owned by `user`, else None (-> 404)."""
    return Notification.objects.filter(pk=notification_id, recipient=user).first()


def preferences_queryset() -> QuerySet:
    return NotificationPreference.objects.select_related("user")
