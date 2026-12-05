"""Serializers for the notification centre and reminder preferences."""

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from rest_framework import serializers

from .models import Notification, NotificationPreference


class NotificationReadSerializer(serializers.ModelSerializer):
    is_read = serializers.BooleanField(read_only=True)

    class Meta:
        model = Notification
        fields = [
            "id",
            "type",
            "title",
            "message",
            "link",
            "is_read",
            "read_at",
            "created_at",
        ]
        read_only_fields = fields


class UnreadCountSerializer(serializers.Serializer):
    count = serializers.IntegerField()


def _valid_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise serializers.ValidationError("Unknown timezone.") from exc
    return value


class NotificationPreferenceSerializer(serializers.ModelSerializer):
    """Reminder preferences — every field optional on PATCH."""

    reminder_days = serializers.ListField(
        child=serializers.IntegerField(min_value=0, max_value=6),
        required=False,
    )
    reminder_timezone = serializers.CharField(
        max_length=64, required=False, validators=[_valid_timezone]
    )

    class Meta:
        model = NotificationPreference
        fields = [
            "reminder_days",
            "reminder_time",
            "reminder_timezone",
            "checkin_enabled",
            "task_enabled",
            "inactivity_enabled",
            "paused",
        ]

    def validate_reminder_days(self, value):
        # De-dupe while preserving order; empty list = no reminders.
        return sorted(set(value))
