"""Business logic for goals and roadmaps. Views must stay thin (AGENTS.md §5)."""

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.ai import services as ai_services

from .models import (
    Goal,
    GoalStatus,
    Roadmap,
    RoadmapStatus,
    RoadmapTask,
    Sprint,
    goal_config_snapshot,
)
from .selectors import active_goal_for_user


class ActiveGoalExists(Exception):
    """Raised when a user already has an ACTIVE goal."""


@transaction.atomic
def create_goal(*, user, data: dict) -> Goal:
    """
    Create the user's goal as ACTIVE. Rejects a second ACTIVE goal —
    both via a pre-check and the DB partial unique constraint (which also
    covers concurrent creates).
    """
    if Goal.objects.filter(user=user, status=GoalStatus.ACTIVE).exists():
        raise ActiveGoalExists("User already has an active goal.")
    try:
        # Nested atomic -> savepoint, so IntegrityError doesn't poison the
        # outer transaction.
        with transaction.atomic():
            return Goal.objects.create(user=user, status=GoalStatus.ACTIVE, **data)
    except IntegrityError as exc:
        raise ActiveGoalExists("User already has an active goal.") from exc


def update_goal(*, goal: Goal, data: dict) -> Goal:
    """Apply validated field updates to an existing goal."""
    for field, value in data.items():
        setattr(goal, field, value)
    goal.save()
    return goal


class NoActiveGoal(Exception):
    """The user has no ACTIVE goal to build a roadmap from."""


class RoadmapAlreadyApproved(Exception):
    """The goal already has an approved roadmap; a second one is rejected."""


@transaction.atomic
def _replace_draft(
    *, user, goal: Goal, payload: dict, prompt_version: str | None = None
) -> Roadmap:
    """Store a fresh DRAFT roadmap, replacing any existing draft.

    Approved roadmaps are never touched, so regeneration cannot corrupt
    an already-approved plan.
    """
    Roadmap.objects.filter(user=user, status=RoadmapStatus.DRAFT).delete()
    return Roadmap.objects.create(
        user=user,
        goal=goal,
        status=RoadmapStatus.DRAFT,
        draft=payload,
        ai_model=ai_services.ai_model_name(),
        prompt_version=prompt_version or ai_services.prompt_version(),
        goal_snapshot=goal_config_snapshot(goal),
    )


def generate_roadmap_for_user(*, user) -> Roadmap:
    """Generate a validated AI draft roadmap for the user's active goal."""
    goal = active_goal_for_user(user)
    if goal is None:
        raise NoActiveGoal("User has no active goal.")
    payload = ai_services.generate_roadmap_payload(goal=goal)
    return _replace_draft(user=user, goal=goal, payload=payload)


class NoApprovedRoadmap(Exception):
    """The goal has no APPROVED roadmap to revise."""


def revise_roadmap_for_user(*, user, feedback: str) -> Roadmap:
    """Generate a revised DRAFT from the learner's feedback on their
    currently approved roadmap.

    The approved roadmap — including per-task progress — goes into the
    prompt; the result is stored as a separate DRAFT via `_replace_draft`,
    so the live plan is untouched until the learner explicitly approves.
    Approval then supersedes the old roadmap atomically (history kept).
    """
    goal = active_goal_for_user(user)
    if goal is None:
        raise NoActiveGoal("User has no active goal.")
    approved = (
        Roadmap.objects.filter(user=user, goal=goal, status=RoadmapStatus.APPROVED)
        .prefetch_related("sprints__tasks")
        .first()
    )
    if approved is None:
        raise NoApprovedRoadmap("No approved roadmap to revise.")
    payload = ai_services.generate_roadmap_revision_payload(
        goal=goal, roadmap=approved, feedback=feedback
    )
    return _replace_draft(
        user=user,
        goal=goal,
        payload=payload,
        prompt_version=ai_services.revision_prompt_version(),
    )


class DraftRoadmapExists(Exception):
    """The user already has an unapproved draft roadmap."""


def create_manual_roadmap_draft(*, user) -> Roadmap:
    """Create an empty manual DRAFT roadmap for the user's active goal.

    The draft is seeded with the fixed weekly sprint layout for the
    goal's duration; sprints and tasks are filled in through the manual
    draft update endpoint and only materialize on explicit approval.
    `ai_model`/`prompt_version` stay blank, marking the manual origin.
    """
    goal = active_goal_for_user(user)
    if goal is None:
        raise NoActiveGoal("User has no active goal.")
    if Roadmap.objects.filter(user=user, status=RoadmapStatus.DRAFT).exists():
        raise DraftRoadmapExists("A draft roadmap already exists.")
    num_sprints = len(ai_services.sprint_plan(goal.target_duration_days))
    draft = {
        "title": "",
        "summary": "",
        "sprints": [{"title": "", "description": "", "tasks": []} for _ in range(num_sprints)],
    }
    try:
        # Nested atomic -> savepoint so a concurrent-create IntegrityError
        # doesn't poison the caller's transaction.
        with transaction.atomic():
            return Roadmap.objects.create(
                user=user,
                goal=goal,
                status=RoadmapStatus.DRAFT,
                draft=draft,
                goal_snapshot=goal_config_snapshot(goal),
            )
    except IntegrityError as exc:
        raise DraftRoadmapExists("A draft roadmap already exists.") from exc


def update_roadmap_draft(*, roadmap: Roadmap, draft: dict) -> Roadmap:
    """Replace a DRAFT roadmap's payload after user edits."""
    if roadmap.status != RoadmapStatus.DRAFT:
        raise RoadmapAlreadyApproved("Roadmap is already approved.")
    roadmap.draft = draft
    roadmap.save(update_fields=["draft", "updated_at"])
    return roadmap


class RoadmapNotDraft(Exception):
    """Only DRAFT roadmaps can be discarded."""


def discard_roadmap_draft(*, roadmap: Roadmap) -> None:
    """Delete a DRAFT roadmap, abandoning the pending AI output.

    Approved and superseded roadmaps are never touched — their sprints
    and tasks (and any progress on them) stay intact.
    """
    if roadmap.status != RoadmapStatus.DRAFT:
        raise RoadmapNotDraft("Only draft roadmaps can be discarded.")
    roadmap.delete()


@transaction.atomic
def approve_roadmap(*, roadmap: Roadmap) -> Roadmap:
    """Materialize a DRAFT roadmap into Sprints/RoadmapTasks, atomically.

    Idempotent: approving an already-approved roadmap returns it unchanged.
    Approving a replacement draft supersedes the goal's previous APPROVED
    roadmap — the old row, sprints and tasks are kept as SUPERSEDED
    history, and the board (which only reads APPROVED roadmaps) switches
    to the new plan only after this transaction commits. The stored draft
    is re-validated before persistence — the model (or a client edit)
    never decides DB structure.
    """
    roadmap = Roadmap.objects.select_for_update().select_related("goal").get(pk=roadmap.pk)
    if roadmap.status == RoadmapStatus.APPROVED:
        return roadmap
    if roadmap.status != RoadmapStatus.DRAFT:
        raise RoadmapAlreadyApproved("Roadmap is already approved.")

    draft = ai_services.validate_roadmap_payload(
        roadmap.draft,
        daily_availability_minutes=roadmap.goal.daily_availability_minutes,
        target_duration_days=roadmap.goal.target_duration_days,
        default_task_minutes=getattr(roadmap.goal, "default_task_minutes", 30),
        default_task_difficulty=getattr(roadmap.goal, "default_task_difficulty", "MEDIUM"),
    )

    try:
        # Nested atomic -> savepoint so a constraint violation doesn't
        # poison the outer transaction.
        with transaction.atomic():
            # Supersede the goal's current approved roadmap (if any) so
            # the one-approved-per-goal constraint holds. If materialize
            # fails below, everything rolls back and the old plan stays
            # active.
            Roadmap.objects.filter(goal=roadmap.goal, status=RoadmapStatus.APPROVED).exclude(
                pk=roadmap.pk
            ).update(status=RoadmapStatus.SUPERSEDED, updated_at=timezone.now())
            if not roadmap.goal_snapshot:
                roadmap.goal_snapshot = goal_config_snapshot(roadmap.goal)
                roadmap.save(update_fields=["goal_snapshot", "updated_at"])
            _materialize_roadmap(roadmap=roadmap, draft=draft)
    except IntegrityError as exc:
        raise RoadmapAlreadyApproved("This goal already has an approved roadmap.") from exc
    return roadmap


def _materialize_roadmap(*, roadmap: Roadmap, draft: dict) -> None:
    from apps.board.services import ensure_default_columns

    # New plan tasks all start in the board's first column (TODO).
    first_column = ensure_default_columns(roadmap.user)[0]
    for sprint_data in draft["sprints"]:
        sprint = Sprint.objects.create(
            roadmap=roadmap,
            title=sprint_data["title"],
            description=sprint_data["description"],
            order=sprint_data["order"],
            start_day=sprint_data["start_day"],
            end_day=sprint_data["end_day"],
        )
        RoadmapTask.objects.bulk_create(
            [
                RoadmapTask(
                    sprint=sprint,
                    title=task["title"],
                    description=task["description"],
                    day=task["day"],
                    order=task["order"],
                    estimated_minutes=task["estimated_minutes"],
                    importance=task.get("importance", "NORMAL"),
                    difficulty=task.get("difficulty", "MEDIUM"),
                    acceptance_criteria=task["acceptance_criteria"],
                    depends_on=task["depends_on"],
                    column=first_column,
                )
                for task in sprint_data["tasks"]
            ]
        )

    roadmap.status = RoadmapStatus.APPROVED
    roadmap.save(update_fields=["status", "updated_at"])
    _notify_roadmap_approved(roadmap)


def _notify_roadmap_approved(roadmap: Roadmap) -> None:
    """In-app notification once the learner's plan goes live.

    Fired via on_commit so it only lands if materialization succeeded;
    the dedupe key keeps repeat approvals of the same roadmap silent.
    """
    from apps.notifications.models import NotificationType
    from apps.notifications.services import notify

    transaction.on_commit(
        lambda: notify(
            recipient=roadmap.user,
            type=NotificationType.ROADMAP_APPROVED,
            title="Your roadmap is approved",
            message=(
                "Your learning plan is live. Your board is ready — "
                "start with the first task when you are."
            ),
            link="/roadmap",
            dedupe_key=f"roadmap-approved:{roadmap.pk}",
        )
    )
