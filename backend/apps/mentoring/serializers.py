from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.accounts.models import User
from apps.board.serializers import MentorTaskReadSerializer
from apps.checkins.serializers import CheckInReadSerializer
from apps.goals.serializers import GoalSerializer, RoadmapSummarySerializer

from .models import FollowUpNote, MentorAssignment


class MentorAssignmentReadSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source="user.email", read_only=True)
    mentor_email = serializers.EmailField(source="mentor.email", read_only=True)
    created_by_email = serializers.EmailField(
        source="created_by.email", read_only=True, default=None
    )

    class Meta:
        model = MentorAssignment
        fields = [
            "id",
            "user",
            "user_email",
            "mentor",
            "mentor_email",
            "started_at",
            "ended_at",
            "reason",
            "is_active",
            "created_by",
            "created_by_email",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class AssignmentCreateSerializer(serializers.Serializer):
    """Client supplies target user + mentor only; actor is server-owned."""

    user = serializers.UUIDField()
    mentor = serializers.UUIDField()
    reason = serializers.CharField(
        max_length=255, required=False, allow_blank=True, default="",
        trim_whitespace=True,
    )


class AssignmentEndSerializer(serializers.Serializer):
    user = serializers.UUIDField()


class AdminMentorSerializer(serializers.ModelSerializer):
    """SCRUM_MASTER row for the admin mentors list. `assigned_count` is
    annotated by the selector; never writable."""

    bio = serializers.CharField(source="mentor_profile.bio", read_only=True, default="")
    assigned_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "role",
            "is_active",
            "bio",
            "assigned_count",
            "date_joined",
        ]
        read_only_fields = fields


class MentorCreateSerializer(serializers.Serializer):
    """Admin-only mentor provisioning. Role is fixed server-side."""

    email = serializers.EmailField()
    first_name = serializers.CharField(
        max_length=150, required=False, allow_blank=True, default="",
        trim_whitespace=True,
    )
    last_name = serializers.CharField(
        max_length=150, required=False, allow_blank=True, default="",
        trim_whitespace=True,
    )

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "An account with this email already exists."
            )
        return value.lower()


class MentorCreatedSerializer(serializers.Serializer):
    """Returned once on creation — carries the temporary password."""

    id = serializers.UUIDField()
    email = serializers.EmailField()
    role = serializers.CharField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    temporary_password = serializers.CharField()


class AssignedUserSummarySerializer(serializers.Serializer):
    """One row of the mentor dashboard's assigned-users list."""

    id = serializers.UUIDField()
    email = serializers.EmailField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    goal_title = serializers.SerializerMethodField()
    goal_status = serializers.SerializerMethodField()
    current_level = serializers.SerializerMethodField()
    last_checkin_date = serializers.DateField(allow_null=True)
    in_progress_count = serializers.IntegerField()

    def _goal(self, obj):
        # `goals` is prefetched ordered by -created_at; first row is latest.
        return next(iter(obj.goals.all()), None)

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_goal_title(self, obj):
        goal = self._goal(obj)
        return goal.title if goal else None

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_goal_status(self, obj):
        goal = self._goal(obj)
        return goal.status if goal else None

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_current_level(self, obj):
        goal = self._goal(obj)
        return goal.current_level if goal else None


class AssignedUserDetailSerializer(serializers.Serializer):
    """Full coaching view of one assigned user (mentor dashboard detail).

    `instance` is a dict built by the view: {"user", "goal", "roadmap",
    "recent_checkins", "active_tasks"} — serializers keep the response
    shape explicit while the view does the fetching.
    """

    user = AssignedUserSummarySerializer()
    goal = serializers.SerializerMethodField()
    roadmap = serializers.SerializerMethodField()
    recent_checkins = serializers.SerializerMethodField()
    active_tasks = serializers.SerializerMethodField()

    @extend_schema_field(GoalSerializer(allow_null=True))
    def get_goal(self, obj):
        return GoalSerializer(obj["goal"]).data if obj["goal"] else None

    @extend_schema_field(RoadmapSummarySerializer(allow_null=True))
    def get_roadmap(self, obj):
        roadmap = obj["roadmap"]
        return RoadmapSummarySerializer(roadmap).data if roadmap else None

    @extend_schema_field(CheckInReadSerializer(many=True))
    def get_recent_checkins(self, obj):
        return CheckInReadSerializer(obj["recent_checkins"], many=True).data

    @extend_schema_field(MentorTaskReadSerializer(many=True))
    def get_active_tasks(self, obj):
        return MentorTaskReadSerializer(obj["active_tasks"], many=True).data


class TodayCheckInSerializer(serializers.Serializer):
    """Today's report excerpt shown on the accountability list."""

    id = serializers.UUIDField()
    report_date = serializers.DateField()
    yesterday_accomplishments = serializers.CharField()
    today_plan = serializers.CharField()
    blockers = serializers.CharField()


class AccountabilityLearnerSerializer(serializers.Serializer):
    """One row of the mentor accountability list.

    `instance` is an AccountabilityRow built by
    apps.mentoring.accountability — keeps response shape explicit while the
    selector does the fetching.
    """

    id = serializers.UUIDField(source="user.pk")
    email = serializers.EmailField(source="user.email")
    first_name = serializers.CharField(source="user.first_name")
    last_name = serializers.CharField(source="user.last_name")
    goal_title = serializers.SerializerMethodField()
    today_status = serializers.SerializerMethodField()
    today_checkin = serializers.SerializerMethodField()
    last_checkin_date = serializers.DateField(allow_null=True)
    tasks_todo = serializers.IntegerField()
    tasks_in_progress = serializers.IntegerField()
    tasks_done = serializers.IntegerField()
    last_activity_at = serializers.DateTimeField(allow_null=True)
    needs_attention = serializers.BooleanField()
    attention_reasons = serializers.ListField(child=serializers.CharField())
    # Backwards-compatible alias used by the existing dashboard card.
    in_progress_count = serializers.IntegerField(source="tasks_in_progress")

    def _goal(self, obj):
        return next(iter(obj.user.goals.all()), None)

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_goal_title(self, obj):
        goal = self._goal(obj)
        return goal.title if goal else None

    @extend_schema_field(serializers.ChoiceField(choices=["submitted", "pending"]))
    def get_today_status(self, obj):
        return "submitted" if obj.today_checkin is not None else "pending"

    @extend_schema_field(TodayCheckInSerializer(allow_null=True))
    def get_today_checkin(self, obj):
        checkin = obj.today_checkin
        if checkin is None:
            return None
        return TodayCheckInSerializer(checkin).data


class MentorDashboardSummarySerializer(serializers.Serializer):
    """Headline counts for the accountability dashboard cards."""

    today = serializers.DateField()
    total_learners = serializers.IntegerField()
    reports_submitted_today = serializers.IntegerField()
    reports_pending_today = serializers.IntegerField()
    learners_with_blockers = serializers.IntegerField()
    learners_needing_attention = serializers.IntegerField()


class FollowUpNoteReadSerializer(serializers.ModelSerializer):
    """One follow-up note. `author`/`user` emails are display-only."""

    author_email = serializers.EmailField(source="author.email", read_only=True)
    user_email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = FollowUpNote
        fields = [
            "id",
            "user",
            "user_email",
            "author",
            "author_email",
            "note",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class FollowUpNoteWriteSerializer(serializers.Serializer):
    """Client-writable fields only; user/author are server-owned."""

    note = serializers.CharField(
        allow_blank=False, trim_whitespace=True, max_length=4000
    )
