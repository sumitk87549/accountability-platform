"""Read queries. Always scoped by the requesting user's role (AGENTS.md §5/§6)."""

from django.db.models import Count, Max, Prefetch, Q, QuerySet

from apps.accounts.models import Role, User
from apps.goals.models import RoadmapStatus, RoadmapTaskStatus

from .models import FollowUpNote, MentorAssignment


def active_assignment_for(user) -> MentorAssignment | None:
    return (
        MentorAssignment.objects.filter(user=user, ended_at__isnull=True)
        .select_related("mentor")
        .first()
    )


def assigned_users_for(mentor) -> "User":
    """Users with an ACTIVE assignment to this scrum master."""
    user_ids = MentorAssignment.objects.filter(
        mentor=mentor, ended_at__isnull=True
    ).values_list("user_id", flat=True)
    return User.objects.filter(pk__in=user_ids, role=Role.USER)


def active_mentors() -> "User":
    return User.objects.filter(role=Role.SCRUM_MASTER, is_active=True)


def assignment_history_for(user) -> "QuerySet[MentorAssignment]":
    """All assignment rows for a user, newest first (history is never deleted)."""
    return (
        MentorAssignment.objects.filter(user=user)
        .select_related("mentor", "created_by")
        .order_by("-started_at")
    )


def mentors_queryset():
    """All SCRUM_MASTER users with profile + live assigned-user count."""
    return (
        User.objects.filter(role=Role.SCRUM_MASTER)
        .select_related("mentor_profile")
        .annotate(
            assigned_count=Count(
                "mentor_assignments_given",
                filter=Q(mentor_assignments_given__ended_at__isnull=True),
            )
        )
        .order_by("email")
    )


def users_queryset():
    """All users with goal + active assignment preloaded for admin views."""
    return (
        User.objects.prefetch_related(
            "goals",
            Prefetch(
                "mentor_assignments",
                queryset=MentorAssignment.objects.filter(
                    ended_at__isnull=True
                ).select_related("mentor"),
                to_attr="active_assignments",
            ),
        )
        .order_by("email")
    )


def followups_for_mentor(mentor, user) -> "QuerySet[FollowUpNote]":
    """The mentor's OWN private notes about `user`.

    Callers must already have verified `user` has an ACTIVE assignment to
    `mentor` — this scopes by author so one scrum master's notes are never
    visible to another (AGENTS.md §6).
    """
    return (
        FollowUpNote.objects.filter(user=user, author=mentor)
        .select_related("author", "user")
        .order_by("-created_at")
    )


def followups_for_admin(*, user=None, author=None) -> "QuerySet[FollowUpNote]":
    """All follow-up notes across the platform (admin visibility only)."""
    qs = FollowUpNote.objects.select_related("author", "user").order_by(
        "-created_at"
    )
    if user is not None:
        qs = qs.filter(user=user)
    if author is not None:
        qs = qs.filter(author=author)
    return qs


def assigned_users_detail_queryset(mentor):
    """Assigned users with goal, last check-in date and in-progress count."""
    return (
        assigned_users_for(mentor)
        .prefetch_related("goals")
        .annotate(
            last_checkin_date=Max("checkins__report_date"),
            in_progress_count=Count(
                "roadmaps__sprints__tasks",
                filter=Q(
                    roadmaps__status=RoadmapStatus.APPROVED,
                    roadmaps__sprints__tasks__status=RoadmapTaskStatus.IN_PROGRESS,
                ),
                distinct=True,
            ),
        )
        .order_by("email")
    )
