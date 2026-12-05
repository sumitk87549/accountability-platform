"""Business rules for check-ins. Views stay thin (AGENTS.md §5)."""

from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone

from .models import CheckIn

EDITABLE_FIELDS = {
    "report_date",
    "yesterday_accomplishments",
    "today_plan",
    "blockers",
    "proof_url",
}

# Past reports are accepted only within this many calendar days.
MAX_REPORT_AGE_DAYS = 90


class InvalidReportDate(Exception):
    """report_date is in the future or older than the allowed window."""


def today_for(user) -> date:
    """'Today' in the server's configured timezone (TIME_ZONE)."""
    return timezone.localdate()


def assert_valid_report_date(report_date: date, user) -> None:
    today = today_for(user)
    oldest = today - timedelta(days=MAX_REPORT_AGE_DAYS)
    if report_date > today or report_date < oldest:
        raise InvalidReportDate(
            f"report_date must be between {oldest.isoformat()} and {today.isoformat()}."
        )


def submit_checkin(*, user, data: dict) -> CheckIn:
    """Create a check-in. Duplicate (user, report_date) -> ValidationError
    via the DB constraint; callers map it to a 409."""
    report_date = data["report_date"]
    assert_valid_report_date(report_date, user)
    with transaction.atomic():
        # Savepoint contains the IntegrityError so callers can map it to 409
        # without poisoning the surrounding transaction.
        return CheckIn.objects.create(
            user=user, **{k: v for k, v in data.items()}
        )


def update_checkin(*, checkin: CheckIn, data: dict) -> CheckIn:
    """Apply validated edits to an existing check-in."""
    for field, value in data.items():
        if field in EDITABLE_FIELDS:
            setattr(checkin, field, value)
    if "report_date" in data:
        assert_valid_report_date(checkin.report_date, checkin.user)
    with transaction.atomic():
        checkin.save()
    return checkin
