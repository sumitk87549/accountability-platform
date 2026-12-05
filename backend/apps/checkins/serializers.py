from rest_framework import serializers

from .models import CheckIn


class CheckInReadSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = CheckIn
        fields = [
            "id",
            "user",
            "user_email",
            "report_date",
            "yesterday_accomplishments",
            "today_plan",
            "blockers",
            "proof_url",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class CheckInTodaySerializer(serializers.Serializer):
    checkin = CheckInReadSerializer(allow_null=True)


class CheckInWriteSerializer(serializers.Serializer):
    """Client-writable fields only. Ownership is never taken from the payload."""

    report_date = serializers.DateField()
    yesterday_accomplishments = serializers.CharField(
        allow_blank=False, trim_whitespace=True
    )
    today_plan = serializers.CharField(allow_blank=False, trim_whitespace=True)
    blockers = serializers.CharField(
        required=False, allow_blank=True, trim_whitespace=True, default=""
    )
    proof_url = serializers.URLField(
        required=False, allow_blank=True, default="", max_length=2048
    )
