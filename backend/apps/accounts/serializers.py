from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.goals.serializers import GoalSerializer, RoadmapSummarySerializer
from apps.mentoring.selectors import active_assignment_for
from apps.mentoring.serializers import MentorAssignmentReadSerializer

from .models import User


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8, max_length=128)
    password_confirm = serializers.CharField(write_only=True, min_length=8, max_length=128)

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value.lower()

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError(
                {"password_confirm": "Passwords do not match."}
            )
        return attrs


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, max_length=128)


class MentorBriefSerializer(serializers.Serializer):
    """The requesting user's own ACTIVE scrum master (learner dashboard).

    Read-only derived data — never writable, never exposes private
    follow-up notes.
    """

    id = serializers.UUIDField()
    name = serializers.CharField()
    email = serializers.EmailField()
    assigned_at = serializers.DateTimeField()


class UserSerializer(serializers.ModelSerializer):
    """Server-owned fields only — role/timezone are never writable here."""

    mentor = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "email", "role", "timezone", "date_joined", "mentor"]
        read_only_fields = fields

    @extend_schema_field(MentorBriefSerializer(allow_null=True))
    def get_mentor(self, obj):
        assignment = active_assignment_for(obj)
        if assignment is None:
            return None
        mentor = assignment.mentor
        name = f"{mentor.first_name} {mentor.last_name}".strip() or mentor.email
        return {
            "id": mentor.id,
            "name": name,
            "email": mentor.email,
            "assigned_at": assignment.started_at,
        }


class AdminUserSerializer(serializers.ModelSerializer):
    """Admin-facing user row. `active_assignments`/`goals` are prefetched
    by the selector; both are read-only derived fields."""

    current_mentor_id = serializers.SerializerMethodField()
    current_mentor_email = serializers.SerializerMethodField()
    goal_title = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "role",
            "timezone",
            "is_active",
            "current_mentor_id",
            "current_mentor_email",
            "goal_title",
            "date_joined",
        ]
        read_only_fields = fields

    def _active_assignment(self, obj):
        return next(iter(getattr(obj, "active_assignments", [])), None)

    def _goal(self, obj):
        return next(iter(obj.goals.all()), None)

    @extend_schema_field(serializers.UUIDField(allow_null=True))
    def get_current_mentor_id(self, obj):
        assignment = self._active_assignment(obj)
        return str(assignment.mentor_id) if assignment else None

    @extend_schema_field(serializers.EmailField(allow_null=True))
    def get_current_mentor_email(self, obj):
        assignment = self._active_assignment(obj)
        return assignment.mentor.email if assignment else None

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_goal_title(self, obj):
        goal = self._goal(obj)
        return goal.title if goal else None


class AdminUserDetailSerializer(serializers.Serializer):
    """Aggregated admin view of one user: profile, goal, approved roadmap
    summary and full assignment history."""

    user = AdminUserSerializer()
    goal = serializers.SerializerMethodField()
    roadmap = serializers.SerializerMethodField()
    active_assignment = serializers.SerializerMethodField()
    assignments = serializers.SerializerMethodField()

    @extend_schema_field(GoalSerializer(allow_null=True))
    def get_goal(self, obj):
        goal = next(iter(obj["user"].goals.all()), None)
        return GoalSerializer(goal).data if goal else None

    @extend_schema_field(RoadmapSummarySerializer(allow_null=True))
    def get_roadmap(self, obj):
        roadmap = obj["roadmap"]
        return RoadmapSummarySerializer(roadmap).data if roadmap else None

    @extend_schema_field(MentorAssignmentReadSerializer(allow_null=True))
    def get_active_assignment(self, obj):
        assignment = next(iter(getattr(obj["user"], "active_assignments", [])), None)
        return (
            MentorAssignmentReadSerializer(assignment).data if assignment else None
        )

    @extend_schema_field(MentorAssignmentReadSerializer(many=True))
    def get_assignments(self, obj):
        return MentorAssignmentReadSerializer(obj["assignments"], many=True).data
