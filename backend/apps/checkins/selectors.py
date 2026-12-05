"""Read queries for check-ins. Always scoped by the requesting user (AGENTS.md §5/§6)."""

import uuid
from datetime import date

from django.db.models import QuerySet

from apps.accounts.models import Role

from .models import CheckIn


def checkins_for_user(user, *, report_date: date | None = None) -> QuerySet:
    """The caller's own reports, newest report_date first."""
    qs = CheckIn.objects.filter(user=user)
    if report_date is not None:
        qs = qs.filter(report_date=report_date)
    return qs


def checkin_for_user(user, checkin_id: uuid.UUID) -> CheckIn | None:
    """A single check-in owned by the user, else None."""
    return CheckIn.objects.filter(pk=checkin_id, user=user).first()


def _assigned_user_ids(mentor):
    """User ids with an ACTIVE assignment to this scrum master."""
    from apps.mentoring.selectors import assigned_users_for

    return assigned_users_for(mentor).values_list("pk", flat=True)


def checkin_for_reader(reader, checkin_id: uuid.UUID) -> CheckIn | None:
    """Read access for detail routes.

    USER -> own rows; SCRUM_MASTER -> rows of users with an ACTIVE
    assignment to them (access ends when the assignment closes); ADMIN ->
    all. Out-of-scope objects return None (-> 404).
    """
    qs = CheckIn.objects.select_related("user")
    if reader.role == Role.ADMIN:
        return qs.filter(pk=checkin_id).first()
    if reader.role == Role.USER:
        return qs.filter(pk=checkin_id, user=reader).first()
    if reader.role == Role.SCRUM_MASTER:
        return qs.filter(
            pk=checkin_id, user_id__in=_assigned_user_ids(reader)
        ).first()
    return None


def checkins_visible_to(reader, *, report_date: date | None = None) -> QuerySet:
    """List scope: own reports for USER, assigned users' reports for
    SCRUM_MASTER, all for ADMIN."""
    qs = CheckIn.objects.select_related("user")
    if reader.role == Role.ADMIN:
        pass
    elif reader.role == Role.USER:
        qs = qs.filter(user=reader)
    elif reader.role == Role.SCRUM_MASTER:
        qs = qs.filter(user_id__in=_assigned_user_ids(reader))
    else:
        qs = qs.none()
    if report_date is not None:
        qs = qs.filter(report_date=report_date)
    return qs
