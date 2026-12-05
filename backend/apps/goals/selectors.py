"""Read queries. Always scoped by the requesting user's role (AGENTS.md §5/§6)."""

from django.db.models import Count, Q

from .models import Goal, GoalStatus, Roadmap, RoadmapStatus, RoadmapTaskStatus


def goal_for_user(user) -> Goal | None:
    """The requesting user's own goal (most recent if several exist)."""
    return Goal.objects.filter(user=user).first()


def active_goal_for_user(user) -> Goal | None:
    """The user's single ACTIVE goal — the input for roadmap generation."""
    return Goal.objects.filter(user=user, status=GoalStatus.ACTIVE).first()


def draft_roadmap_for_user(user) -> Roadmap | None:
    """The user's current DRAFT roadmap (at most one exists)."""
    return Roadmap.objects.filter(user=user, status=RoadmapStatus.DRAFT).first()


def current_roadmap_for_user(user) -> Roadmap | None:
    """The user's live roadmap: a pending DRAFT takes precedence (it is
    awaiting review), otherwise the approved one."""
    draft = draft_roadmap_for_user(user)
    if draft is not None:
        return draft
    return Roadmap.objects.filter(
        user=user, status=RoadmapStatus.APPROVED
    ).first()


def approved_roadmap_for_user(user) -> Roadmap | None:
    """The user's APPROVED roadmap, ignoring any pending DRAFT."""
    return Roadmap.objects.filter(
        user=user, status=RoadmapStatus.APPROVED
    ).first()


def approved_roadmap_summary_for_user(user) -> Roadmap | None:
    """The user's APPROVED roadmap annotated with sprint/task counts.

    Used by admin and mentor coaching views — scoped to a single user
    whose access was already verified by the caller.
    """
    return (
        Roadmap.objects.filter(user=user, status=RoadmapStatus.APPROVED)
        .annotate(
            sprint_count=Count("sprints", distinct=True),
            total_tasks=Count("sprints__tasks", distinct=True),
            done_tasks=Count(
                "sprints__tasks",
                filter=Q(sprints__tasks__status=RoadmapTaskStatus.DONE),
                distinct=True,
            ),
        )
        .first()
    )
