from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.goals.models import (
    RoadmapTask,
    Sprint,
    TaskDifficulty,
    TaskImportance,
)

from .models import BoardColumn, BoardColumnColor


class BoardColumnSerializer(serializers.ModelSerializer):
    """A board column; `task_count` is annotated by the list selector."""

    task_count = serializers.SerializerMethodField()

    @extend_schema_field(serializers.IntegerField)
    def get_task_count(self, obj) -> int:
        if hasattr(obj, "task_count"):
            return obj.task_count
        return obj.tasks.count()

    class Meta:
        model = BoardColumn
        fields = [
            "id",
            "name",
            "color",
            "position",
            "is_done",
            "task_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class BoardColumnWriteSerializer(serializers.Serializer):
    """Client-writable column fields. `owner` is derived server-side."""

    name = serializers.CharField(max_length=60, min_length=1, trim_whitespace=True)
    color = serializers.ChoiceField(
        choices=BoardColumnColor.choices,
        required=False,
        default=BoardColumnColor.SLATE,
    )


class BoardColumnUpdateSerializer(serializers.Serializer):
    """Partial column edit: rename, recolor or reposition (`position`
    is a target index, not an absolute value)."""

    name = serializers.CharField(max_length=60, min_length=1, trim_whitespace=True, required=False)
    color = serializers.ChoiceField(choices=BoardColumnColor.choices, required=False)
    position = serializers.IntegerField(min_value=0, required=False)


class TaskReadSerializer(serializers.ModelSerializer):
    sprint = serializers.UUIDField(source="sprint_id", read_only=True)
    sprint_title = serializers.CharField(source="sprint.title", read_only=True)
    sprint_order = serializers.IntegerField(source="sprint.order", read_only=True)
    roadmap = serializers.UUIDField(source="sprint.roadmap_id", read_only=True)
    column = serializers.UUIDField(source="column_id", read_only=True)
    column_name = serializers.CharField(source="column.name", read_only=True)
    owner_id = serializers.UUIDField(source="sprint.roadmap.user_id", read_only=True)
    last_modified_by = serializers.UUIDField(
        source="last_modified_by_id", read_only=True, allow_null=True
    )
    last_modified_by_email = serializers.EmailField(source="last_modified_by.email", read_only=True)

    class Meta:
        model = RoadmapTask
        fields = [
            "id",
            "sprint",
            "sprint_title",
            "sprint_order",
            "roadmap",
            "owner_id",
            "column",
            "column_name",
            "title",
            "description",
            "day",
            "order",
            "estimated_minutes",
            "acceptance_criteria",
            "depends_on",
            "importance",
            "difficulty",
            "status",
            "last_modified_by",
            "last_modified_by_email",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class TaskCreateSerializer(serializers.Serializer):
    """Learner/mentor task creation on an APPROVED roadmap sprint.

    Ownership is derived from the sprint's roadmap — never trusted
    from the client. `order` is assigned server-side (next free slot).
    """

    sprint = serializers.UUIDField()
    column = serializers.UUIDField(required=False)
    title = serializers.CharField(max_length=200, min_length=3, trim_whitespace=True)
    description = serializers.CharField(
        max_length=2000,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
        default="",
    )
    day = serializers.IntegerField(min_value=1, max_value=365)
    estimated_minutes = serializers.IntegerField(min_value=5, max_value=240, required=False)
    importance = serializers.ChoiceField(choices=TaskImportance.choices, required=False)
    difficulty = serializers.ChoiceField(choices=TaskDifficulty.choices, required=False)
    acceptance_criteria = serializers.CharField(
        max_length=2000,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
        default="",
    )


class SprintOptionSerializer(serializers.ModelSerializer):
    """Lightweight sprint row for board pickers (no nested tasks)."""

    roadmap = serializers.UUIDField(source="roadmap_id", read_only=True)

    class Meta:
        model = Sprint
        fields = ["id", "roadmap", "title", "order", "start_day", "end_day"]
        read_only_fields = fields


class MentorTaskReadSerializer(TaskReadSerializer):
    """Task row for mentor coaching views — adds the owning learner."""

    owner_email = serializers.EmailField(source="sprint.roadmap.user.email", read_only=True)

    class Meta(TaskReadSerializer.Meta):
        fields = TaskReadSerializer.Meta.fields + ["owner_id", "owner_email"]


class TaskUpdateSerializer(serializers.Serializer):
    """Client-writable fields only. Ownership, sprint, roadmap, day/order
    and depends_on are server-owned and never accepted. Board position is
    set via `column` (a BoardColumn UUID on the same owner's board); the
    derived `status` is read-only."""

    column = serializers.UUIDField(required=False)
    title = serializers.CharField(
        max_length=200, min_length=3, trim_whitespace=True, required=False
    )
    description = serializers.CharField(
        max_length=2000,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
    )
    estimated_minutes = serializers.IntegerField(min_value=5, max_value=480, required=False)
    acceptance_criteria = serializers.CharField(
        max_length=2000,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
    )
    importance = serializers.ChoiceField(choices=TaskImportance.choices, required=False)
    difficulty = serializers.ChoiceField(choices=TaskDifficulty.choices, required=False)
