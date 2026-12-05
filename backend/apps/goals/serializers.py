from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import (
    DEFAULT_TARGET_DURATION_DAYS,
    MAX_TARGET_DURATION_DAYS,
    Goal,
    GoalLevel,
    PreferredLanguage,
    Roadmap,
    RoadmapTask,
    SessionSlot,
    Sprint,
    TaskDifficulty,
    TaskImportance,
)

DAYS_PER_SPRINT = 7
MAX_SPRINTS = -(-MAX_TARGET_DURATION_DAYS // DAYS_PER_SPRINT)  # ceil(365/7)

DURATION_UNIT_TO_DAYS = {"DAYS": 1, "MONTHS": 30}
DURATION_UNIT_CHOICES = [("DAYS", "Days"), ("MONTHS", "Months")]


class GoalWriteSerializer(serializers.Serializer):
    """Validated input for create/update. Ownership and status are
    server-owned and never accepted from the client.

    Duration arrives as `target_duration` + `target_duration_unit`
    (DAYS|MONTHS) and is converted to canonical `target_duration_days`
    before it reaches the service layer.
    """

    title = serializers.CharField(
        max_length=200, min_length=3, trim_whitespace=True
    )
    description = serializers.CharField(
        max_length=2000,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
        default="",
    )
    current_level = serializers.ChoiceField(choices=GoalLevel.choices)
    daily_availability_minutes = serializers.IntegerField(min_value=1, max_value=1440)
    target_duration = serializers.IntegerField(min_value=1, required=False)
    target_duration_unit = serializers.ChoiceField(
        choices=DURATION_UNIT_CHOICES, required=False
    )
    preferred_session_slot = serializers.ChoiceField(choices=SessionSlot.choices)
    preferred_language = serializers.ChoiceField(choices=PreferredLanguage.choices)
    default_task_minutes = serializers.IntegerField(
        min_value=5, max_value=240, required=False
    )
    default_task_difficulty = serializers.ChoiceField(
        choices=TaskDifficulty.choices, required=False
    )

    def validate(self, attrs):
        amount = attrs.pop("target_duration", None)
        unit = attrs.pop("target_duration_unit", None)
        if (amount is None) != (unit is None):
            raise serializers.ValidationError(
                {
                    "target_duration": (
                        "Provide both target_duration and target_duration_unit."
                    )
                }
            )
        if amount is not None:
            days = amount * DURATION_UNIT_TO_DAYS[unit]
            if days > MAX_TARGET_DURATION_DAYS:
                raise serializers.ValidationError(
                    {
                        "target_duration": (
                            f"Target duration cannot exceed "
                            f"{MAX_TARGET_DURATION_DAYS} days."
                        )
                    }
                )
            attrs["target_duration_days"] = days
        return attrs


class GoalSerializer(serializers.ModelSerializer):
    class Meta:
        model = Goal
        fields = [
            "id",
            "title",
            "description",
            "current_level",
            "daily_availability_minutes",
            "target_duration_days",
            "preferred_session_slot",
            "preferred_language",
            "default_task_minutes",
            "default_task_difficulty",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


# --- Roadmap draft payload (validated AI output / user edits) ---


class RoadmapDraftTaskSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, trim_whitespace=True)
    description = serializers.CharField(
        max_length=2000,
        required=False,
        allow_blank=True,
        default="",
        trim_whitespace=True,
    )
    day = serializers.IntegerField(min_value=1, max_value=MAX_TARGET_DURATION_DAYS)
    estimated_minutes = serializers.IntegerField(min_value=5, max_value=240)
    importance = serializers.ChoiceField(
        choices=TaskImportance.choices, required=False
    )
    difficulty = serializers.ChoiceField(
        choices=TaskDifficulty.choices, required=False
    )
    acceptance_criteria = serializers.CharField(
        max_length=2000, trim_whitespace=True
    )
    depends_on = serializers.ListField(
        child=serializers.IntegerField(min_value=0),
        required=False,
        default=list,
    )


class RoadmapDraftSprintSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, trim_whitespace=True)
    description = serializers.CharField(
        max_length=2000,
        required=False,
        allow_blank=True,
        default="",
        trim_whitespace=True,
    )
    tasks = serializers.ListField(
        child=RoadmapDraftTaskSerializer(), max_length=30
    )


class RoadmapDraftSerializer(serializers.Serializer):
    """The draft JSON stored on Roadmap.draft — same shape for read and write.

    Sprint count and day windows derive from the goal's
    `target_duration_days` (passed via serializer context); the final
    sprint may be shorter than 7 days.
    """

    title = serializers.CharField(
        max_length=200, required=False, allow_blank=True, default="",
        trim_whitespace=True,
    )
    summary = serializers.CharField(
        max_length=2000, required=False, allow_blank=True, default="",
        trim_whitespace=True,
    )
    sprints = serializers.ListField(
        child=RoadmapDraftSprintSerializer(), min_length=1, max_length=MAX_SPRINTS
    )

    def _duration_days(self):
        return self.context.get(
            "target_duration_days", DEFAULT_TARGET_DURATION_DAYS
        )

    def validate(self, attrs):
        duration_days = self._duration_days()
        num_sprints = -(-duration_days // DAYS_PER_SPRINT)
        if len(attrs["sprints"]) != num_sprints:
            raise serializers.ValidationError(
                {
                    "sprints": (
                        f"Roadmap must contain exactly {num_sprints} sprints "
                        f"for a {duration_days}-day goal."
                    )
                }
            )
        for sprint_index, sprint in enumerate(attrs["sprints"]):
            start = sprint_index * DAYS_PER_SPRINT + 1
            end = min(start + DAYS_PER_SPRINT - 1, duration_days)
            for i, task in enumerate(sprint["tasks"]):
                if not start <= task["day"] <= end:
                    raise serializers.ValidationError(
                        {
                            "sprints": (
                                f"Sprint {sprint_index + 1} task {i + 1} day must "
                                f"be between {start} and {end}."
                            )
                        }
                    )
                bad_deps = [
                    d for d in task.get("depends_on", []) if d < 0 or d >= i
                ]
                if bad_deps:
                    raise serializers.ValidationError(
                        {
                            "sprints": (
                                f"Sprint {sprint_index + 1} task {i + 1} "
                                "depends_on must reference earlier tasks."
                            )
                        }
                    )
        return attrs


class RoadmapDraftUpdateSerializer(serializers.Serializer):
    draft = RoadmapDraftSerializer()


# --- Manual builder draft (relaxed: validated fully at approval) ---


class ManualDraftTaskSerializer(serializers.Serializer):
    """Task shape accepted from the manual roadmap builder.

    Only structural checks run here — sprint count, per-sprint task
    counts, day windows and acceptance criteria are enforced when the
    draft is approved (`validate_roadmap_payload`), so a partially
    built plan can be saved at any point.
    """

    title = serializers.CharField(max_length=200, trim_whitespace=True)
    description = serializers.CharField(
        max_length=2000,
        required=False,
        allow_blank=True,
        default="",
        trim_whitespace=True,
    )
    day = serializers.IntegerField(
        min_value=1, max_value=MAX_TARGET_DURATION_DAYS
    )
    estimated_minutes = serializers.IntegerField(
        min_value=5, max_value=240, required=False
    )
    importance = serializers.ChoiceField(
        choices=TaskImportance.choices, required=False
    )
    difficulty = serializers.ChoiceField(
        choices=TaskDifficulty.choices, required=False
    )
    acceptance_criteria = serializers.CharField(
        max_length=2000,
        required=False,
        allow_blank=True,
        default="",
        trim_whitespace=True,
    )
    depends_on = serializers.ListField(
        child=serializers.IntegerField(min_value=0),
        required=False,
        default=list,
    )


class ManualDraftSprintSerializer(serializers.Serializer):
    title = serializers.CharField(
        max_length=200,
        required=False,
        allow_blank=True,
        default="",
        trim_whitespace=True,
    )
    description = serializers.CharField(
        max_length=2000,
        required=False,
        allow_blank=True,
        default="",
        trim_whitespace=True,
    )
    tasks = serializers.ListField(
        child=ManualDraftTaskSerializer(), max_length=30
    )


class ManualDraftSerializer(serializers.Serializer):
    """Whole-draft payload accepted from the manual builder (PUT)."""

    title = serializers.CharField(
        max_length=200,
        required=False,
        allow_blank=True,
        default="",
        trim_whitespace=True,
    )
    summary = serializers.CharField(
        max_length=2000,
        required=False,
        allow_blank=True,
        default="",
        trim_whitespace=True,
    )
    sprints = serializers.ListField(
        child=ManualDraftSprintSerializer(), max_length=MAX_SPRINTS
    )


class RoadmapReviseSerializer(serializers.Serializer):
    """Learner feedback driving an AI roadmap revision."""

    feedback = serializers.CharField(
        min_length=3, max_length=2000, trim_whitespace=True
    )


# --- Persisted (approved) roadmap rows ---


class RoadmapTaskReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = RoadmapTask
        fields = [
            "id",
            "title",
            "description",
            "day",
            "order",
            "estimated_minutes",
            "importance",
            "difficulty",
            "acceptance_criteria",
            "depends_on",
            "status",
        ]
        read_only_fields = fields


class SprintReadSerializer(serializers.ModelSerializer):
    tasks = RoadmapTaskReadSerializer(many=True, read_only=True)

    class Meta:
        model = Sprint
        fields = [
            "id",
            "title",
            "description",
            "order",
            "start_day",
            "end_day",
            "tasks",
        ]
        read_only_fields = fields


class RoadmapSummarySerializer(serializers.ModelSerializer):
    """Lightweight roadmap view for admin/mentor coaching screens.

    Expects the queryset to be annotated by
    `selectors.approved_roadmap_summary_for_user` (sprint/task counts).
    """

    title = serializers.SerializerMethodField()
    summary = serializers.SerializerMethodField()
    sprint_count = serializers.IntegerField(read_only=True)
    total_tasks = serializers.IntegerField(read_only=True)
    done_tasks = serializers.IntegerField(read_only=True)
    target_duration_days = serializers.IntegerField(
        source="goal.target_duration_days", read_only=True
    )
    is_outdated = serializers.ReadOnlyField()

    class Meta:
        model = Roadmap
        fields = [
            "id",
            "status",
            "title",
            "summary",
            "sprint_count",
            "total_tasks",
            "done_tasks",
            "target_duration_days",
            "is_outdated",
            "created_at",
        ]
        read_only_fields = fields

    def _draft_str(self, obj, key):
        draft = obj.draft if isinstance(obj.draft, dict) else {}
        value = draft.get(key, "")
        return value if isinstance(value, str) else ""

    @extend_schema_field(serializers.CharField(allow_blank=True))
    def get_title(self, obj):
        return self._draft_str(obj, "title")

    @extend_schema_field(serializers.CharField(allow_blank=True))
    def get_summary(self, obj):
        return self._draft_str(obj, "summary")


class RoadmapSerializer(serializers.ModelSerializer):
    draft = RoadmapDraftSerializer(read_only=True)
    sprints = SprintReadSerializer(many=True, read_only=True)
    target_duration_days = serializers.IntegerField(
        source="goal.target_duration_days", read_only=True
    )
    is_outdated = serializers.ReadOnlyField()

    class Meta:
        model = Roadmap
        fields = [
            "id",
            "goal",
            "status",
            "ai_model",
            "prompt_version",
            "target_duration_days",
            "is_outdated",
            "draft",
            "sprints",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
