"""Read queries for the task board. Always scoped to the requesting user."""

import uuid

from django.db import models

from apps.accounts.models import Role
from apps.board.models import BoardColumn
from apps.goals.models import (
    RoadmapStatus,
    RoadmapTask,
    RoadmapTaskStatus,
    Sprint,
)
from apps.mentoring.models import MentorAssignment


def _approved_tasks_qs():
    return RoadmapTask.objects.filter(
        sprint__roadmap__status=RoadmapStatus.APPROVED
    ).select_related("sprint__roadmap__user", "last_modified_by", "column")


def can_access_learner(actor, learner) -> bool:
    """Whether `actor` may view/manage `learner`'s task board.

    USER -> only themselves; SCRUM_MASTER -> users with an ACTIVE
    assignment to them; ADMIN -> everyone. Out-of-scope callers get
    False so views can 404 without leaking existence.
    """
    if actor.pk == learner.pk and actor.role == Role.USER:
        return True
    if actor.role == Role.SCRUM_MASTER:
        return MentorAssignment.objects.filter(
            user=learner, mentor=actor, ended_at__isnull=True
        ).exists()
    return actor.role == Role.ADMIN


def tasks_for_user(user, *, sprint_id=None, status=None, column_id=None):
    """Tasks on the user's own APPROVED roadmap, board order.

    Draft roadmaps never surface tasks — rows only exist after approval.
    """
    qs = (
        RoadmapTask.objects.filter(
            sprint__roadmap__user=user,
            sprint__roadmap__status=RoadmapStatus.APPROVED,
        )
        .select_related("sprint__roadmap", "last_modified_by", "column")
        .order_by("sprint__order", "day", "order")
    )
    if sprint_id is not None:
        qs = qs.filter(sprint_id=sprint_id)
    if status is not None:
        qs = qs.filter(status=status)
    if column_id is not None:
        qs = qs.filter(column_id=column_id)
    return qs


def tasks_for_actor(actor, *, learner=None, sprint_id=None, status=None, column_id=None):
    """Board tasks for `learner` (defaults to the actor) if permitted.

    Returns None when the actor may not see this learner's board.
    """
    target = learner if learner is not None else actor
    if target is None or not can_access_learner(actor, target):
        return None
    return tasks_for_user(target, sprint_id=sprint_id, status=status, column_id=column_id)


def task_for_user(user, task_id: uuid.UUID) -> RoadmapTask | None:
    """A single task owned by the user via an approved roadmap, else None."""
    return (
        RoadmapTask.objects.filter(
            pk=task_id,
            sprint__roadmap__user=user,
            sprint__roadmap__status=RoadmapStatus.APPROVED,
        )
        .select_related("sprint__roadmap", "last_modified_by", "column")
        .first()
    )


def task_for_actor(actor, task_id: uuid.UUID) -> RoadmapTask | None:
    """A task the actor may view/edit: owner, assigned scrum master, admin."""
    task = (
        _approved_tasks_qs().filter(pk=task_id).select_related("sprint__roadmap", "column").first()
    )
    if task is None:
        return None
    owner = task.sprint.roadmap.user
    if not can_access_learner(actor, owner):
        return None
    return task


def sprints_for_actor(actor, *, learner=None):
    """Sprints on the learner's APPROVED roadmap(s), board order.

    Returns None when the actor may not see this learner's board —
    mirrors `tasks_for_actor` scoping exactly.
    """
    target = learner if learner is not None else actor
    if target is None or not can_access_learner(actor, target):
        return None
    return (
        Sprint.objects.filter(
            roadmap__user=target,
            roadmap__status=RoadmapStatus.APPROVED,
        )
        .select_related("roadmap")
        .order_by("roadmap__created_at", "order")
    )


def sprint_for_actor(actor, sprint_id: uuid.UUID) -> Sprint | None:
    """A sprint on an APPROVED roadmap whose board the actor may manage."""
    sprint = (
        Sprint.objects.filter(pk=sprint_id, roadmap__status=RoadmapStatus.APPROVED)
        .select_related("roadmap__user")
        .first()
    )
    if sprint is None:
        return None
    if not can_access_learner(actor, sprint.roadmap.user):
        return None
    return sprint


def columns_for_actor(actor, *, learner=None):
    """Ordered board columns for `learner` (defaults to the actor).

    Provisions the default columns on first access. Returns None when the
    actor may not see this learner's board — mirrors tasks_for_actor.
    """
    from . import services

    target = learner if learner is not None else actor
    if target is None or not can_access_learner(actor, target):
        return None
    services.ensure_default_columns(target)
    return (
        BoardColumn.objects.filter(owner=target)
        .annotate(task_count=models.Count("tasks", distinct=True))
        .order_by("position", "created_at")
    )


def column_for_actor(actor, column_id: uuid.UUID) -> BoardColumn | None:
    """A column whose owner's board the actor may manage, else None."""
    column = BoardColumn.objects.filter(pk=column_id).select_related("owner").first()
    if column is None:
        return None
    if not can_access_learner(actor, column.owner):
        return None
    return column


def active_tasks_for_mentor(mentor) -> "RoadmapTask":
    """IN_PROGRESS tasks across all users currently assigned to `mentor`.

    Read-only accountability view — superseded by the collaborative
    board; kept for the mentor dashboard summary.
    """
    if mentor.role != Role.SCRUM_MASTER:
        return RoadmapTask.objects.none()
    return (
        RoadmapTask.objects.filter(
            sprint__roadmap__status=RoadmapStatus.APPROVED,
            status=RoadmapTaskStatus.IN_PROGRESS,
            sprint__roadmap__user__mentor_assignments__mentor=mentor,
            sprint__roadmap__user__mentor_assignments__ended_at__isnull=True,
        )
        .select_related("sprint__roadmap__user", "last_modified_by", "column")
        .order_by("sprint__roadmap__user__email", "sprint__order", "day", "order")
    )


def active_tasks_for_user(user) -> "RoadmapTask":
    """IN_PROGRESS tasks on the user's own approved roadmap."""
    return tasks_for_user(user, status=RoadmapTaskStatus.IN_PROGRESS)
