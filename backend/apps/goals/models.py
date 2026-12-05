from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from apps.core.models import BaseModel

DEFAULT_TARGET_DURATION_DAYS = 30
MAX_TARGET_DURATION_DAYS = 365


class GoalStatus(models.TextChoices):
    DRAFT = "DRAFT", _("Draft")
    ACTIVE = "ACTIVE", _("Active")


class GoalLevel(models.TextChoices):
    BEGINNER = "BEGINNER", _("Beginner")
    INTERMEDIATE = "INTERMEDIATE", _("Intermediate")
    ADVANCED = "ADVANCED", _("Advanced")


class SessionSlot(models.TextChoices):
    MORNING = "MORNING", _("Morning")
    AFTERNOON = "AFTERNOON", _("Afternoon")
    EVENING = "EVENING", _("Evening")
    FLEXIBLE = "FLEXIBLE", _("Flexible")


class PreferredLanguage(models.TextChoices):
    ENGLISH = "ENGLISH", _("English")
    HINDI = "HINDI", _("Hindi")


class TaskImportance(models.TextChoices):
    LOW = "LOW", _("Low")
    NORMAL = "NORMAL", _("Normal")
    HIGH = "HIGH", _("High")
    CRITICAL = "CRITICAL", _("Critical")


class TaskDifficulty(models.TextChoices):
    EASY = "EASY", _("Easy")
    MEDIUM = "MEDIUM", _("Medium")
    HARD = "HARD", _("Hard")


class Goal(BaseModel):
    """
    A user's learning goal collected during onboarding.
    At most one ACTIVE goal per user — enforced by a partial unique
    constraint at the DB level (AGENTS.md §7). DRAFT is reserved for
    future roadmap-generation flows; submitted goals are ACTIVE.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="goals",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    current_level = models.CharField(max_length=20, choices=GoalLevel.choices)
    daily_availability_minutes = models.PositiveIntegerField()
    target_duration_days = models.PositiveIntegerField(default=DEFAULT_TARGET_DURATION_DAYS)
    preferred_session_slot = models.CharField(max_length=20, choices=SessionSlot.choices)
    preferred_language = models.CharField(max_length=10, choices=PreferredLanguage.choices)
    default_task_minutes = models.PositiveIntegerField(default=30)
    default_task_difficulty = models.CharField(
        max_length=10,
        choices=TaskDifficulty.choices,
        default=TaskDifficulty.MEDIUM,
    )
    status = models.CharField(max_length=10, choices=GoalStatus.choices, default=GoalStatus.DRAFT)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=Q(status=GoalStatus.ACTIVE),
                name="one_active_goal_per_user",
            ),
            models.CheckConstraint(
                condition=Q(
                    target_duration_days__gte=1,
                    target_duration_days__lte=MAX_TARGET_DURATION_DAYS,
                ),
                name="goal_target_duration_within_limits",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "status"]),
        ]

    def __str__(self):
        return f"Goal({self.user.email}: {self.title})"


class RoadmapStatus(models.TextChoices):
    DRAFT = "DRAFT", _("Draft")
    APPROVED = "APPROVED", _("Approved")
    SUPERSEDED = "SUPERSEDED", _("Superseded")


# Goal settings captured on a roadmap at generation time. When any of
# these change, an approved roadmap is considered outdated.
GOAL_SNAPSHOT_FIELDS = (
    "title",
    "description",
    "current_level",
    "daily_availability_minutes",
    "target_duration_days",
    "preferred_session_slot",
    "preferred_language",
)


def goal_config_snapshot(goal: "Goal") -> dict:
    """The goal configuration a roadmap was generated from."""
    return {field: getattr(goal, field) for field in GOAL_SNAPSHOT_FIELDS}


class RoadmapTaskStatus(models.TextChoices):
    TODO = "TODO", _("To do")
    IN_PROGRESS = "IN_PROGRESS", _("In progress")
    DONE = "DONE", _("Done")


class Roadmap(BaseModel):
    """
    An AI-generated learning roadmap for a goal.

    While DRAFT, the validated model output lives in `draft` (JSON) and no
    Sprint/RoadmapTask rows exist yet — drafts can be regenerated or edited
    freely. APPROVED roadmaps materialize their sprints/tasks once,
    atomically, and are never mutated by regeneration.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="roadmaps",
    )
    goal = models.ForeignKey(
        Goal,
        on_delete=models.CASCADE,
        related_name="roadmaps",
    )
    status = models.CharField(
        max_length=10, choices=RoadmapStatus.choices, default=RoadmapStatus.DRAFT
    )
    draft = models.JSONField(default=dict, blank=True)
    ai_model = models.CharField(max_length=100, blank=True, default="")
    prompt_version = models.CharField(max_length=50, blank=True, default="")
    goal_snapshot = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["goal"],
                condition=Q(status=RoadmapStatus.APPROVED),
                name="one_approved_roadmap_per_goal",
            ),
            models.UniqueConstraint(
                fields=["user"],
                condition=Q(status=RoadmapStatus.DRAFT),
                name="one_draft_roadmap_per_user",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "status"]),
            models.Index(fields=["goal", "status"]),
        ]

    @property
    def is_outdated(self) -> bool:
        """True when the goal settings changed since this roadmap's
        snapshot was taken. Roadmaps without a snapshot (pre-feature
        rows) are not flagged."""
        if not self.goal_snapshot:
            return False
        return self.goal_snapshot != goal_config_snapshot(self.goal)

    def __str__(self):
        return f"Roadmap({self.user.email}: {self.status})"


class Sprint(BaseModel):
    """One weekly sprint of an approved roadmap (days are roadmap-relative)."""

    roadmap = models.ForeignKey(Roadmap, on_delete=models.CASCADE, related_name="sprints")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    order = models.PositiveIntegerField()
    start_day = models.PositiveIntegerField()
    end_day = models.PositiveIntegerField()

    class Meta:
        ordering = ["roadmap", "order"]
        constraints = [
            models.UniqueConstraint(
                fields=["roadmap", "order"], name="unique_sprint_order_per_roadmap"
            ),
        ]

    def __str__(self):
        return f"Sprint({self.roadmap_id}: {self.order} {self.title})"


class RoadmapTask(BaseModel):
    """A daily learning task inside a sprint of an approved roadmap."""

    sprint = models.ForeignKey(Sprint, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    day = models.PositiveIntegerField()
    order = models.PositiveIntegerField()
    estimated_minutes = models.PositiveIntegerField()
    acceptance_criteria = models.TextField(blank=True, default="")
    depends_on = models.JSONField(default=list, blank=True)
    importance = models.CharField(
        max_length=10,
        choices=TaskImportance.choices,
        default=TaskImportance.NORMAL,
    )
    difficulty = models.CharField(
        max_length=10,
        choices=TaskDifficulty.choices,
        default=TaskDifficulty.MEDIUM,
    )
    status = models.CharField(
        max_length=15,
        choices=RoadmapTaskStatus.choices,
        default=RoadmapTaskStatus.TODO,
    )
    # Board position on the owner's dynamic Kanban board. `status` is a
    # denormalized summary derived from the column (done column -> DONE,
    # first column -> TODO, anything between -> IN_PROGRESS) so existing
    # reporting keeps working. PROTECT: a column with tasks can never be
    # deleted — tasks must be moved first.
    column = models.ForeignKey(
        "board.BoardColumn",
        on_delete=models.PROTECT,
        related_name="tasks",
    )
    last_modified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        ordering = ["sprint", "day", "order"]
        constraints = [
            models.UniqueConstraint(
                fields=["sprint", "order"], name="unique_task_order_per_sprint"
            ),
        ]
        indexes = [
            models.Index(fields=["sprint", "day"]),
            models.Index(fields=["sprint", "status"]),
        ]

    def __str__(self):
        return f"RoadmapTask({self.title})"
