"""Mentor dashboard + admin mentor-management endpoints.

Mentor reads are always scoped to users with an ACTIVE assignment to the
requesting scrum master (AGENTS.md §6); out-of-scope objects 404.
"""

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.board import selectors as board_selectors
from apps.board.serializers import MentorTaskReadSerializer
from apps.checkins.models import CheckIn
from apps.core.pagination import StandardPagination
from apps.core.permissions import IsAdmin, IsScrumMaster
from apps.goals import selectors as goal_selectors

from . import accountability, selectors, services
from .serializers import (
    AccountabilityLearnerSerializer,
    AdminMentorSerializer,
    AssignedUserDetailSerializer,
    FollowUpNoteReadSerializer,
    FollowUpNoteWriteSerializer,
    MentorCreatedSerializer,
    MentorCreateSerializer,
    MentorDashboardSummarySerializer,
)

User = get_user_model()

RECENT_CHECKINS_LIMIT = 10


class AdminMentorListCreateView(APIView):
    """GET/POST /api/v1/admin/mentors/ — list or provision scrum masters.

    POST creates the account with SCRUM_MASTER role + MentorProfile and a
    server-generated temporary password (returned once). Public signup can
    never select this role — RegisterSerializer has no role field.
    """

    permission_classes = [IsAdmin]

    @extend_schema(responses={200: AdminMentorSerializer(many=True)})
    def get(self, request):
        qs = selectors.mentors_queryset()
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(
            AdminMentorSerializer(page, many=True).data
        )

    @extend_schema(
        request=MentorCreateSerializer, responses={201: MentorCreatedSerializer}
    )
    def post(self, request):
        serializer = MentorCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            user, temporary_password = services.create_scrum_master(
                email=data["email"],
                first_name=data.get("first_name", ""),
                last_name=data.get("last_name", ""),
                actor=request.user,
            )
        except DjangoValidationError as exc:
            return Response(
                {
                    "code": "invalid_mentor",
                    "message": exc.messages[0] if exc.messages else "Invalid mentor.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            MentorCreatedSerializer(
                {
                    "id": user.id,
                    "email": user.email,
                    "role": user.role,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "temporary_password": temporary_password,
                }
            ).data,
            status=status.HTTP_201_CREATED,
        )


class MentorDashboardSummaryView(APIView):
    """GET /api/v1/mentor/dashboard/ — accountability headline counts.

    Counts are computed from real CheckIn/RoadmapTask data for the
    caller's ACTIVE assignments only; "today" is the configured Django
    local date (TIME_ZONE).
    """

    permission_classes = [IsScrumMaster]

    @extend_schema(responses={200: MentorDashboardSummarySerializer})
    def get(self, request):
        summary = accountability.dashboard_summary(request.user)
        return Response(MentorDashboardSummarySerializer(summary).data)


class AssignedUsersView(APIView):
    """GET /api/v1/mentor/assigned-users/ — the caller's active mentees.

    Each row carries today's check-in status/content, task progress,
    last activity and deterministic needs-attention flags.
    ?filter=all|reported|pending|blockers|attention (default all).
    """

    permission_classes = [IsScrumMaster]

    @extend_schema(responses={200: AccountabilityLearnerSerializer(many=True)})
    def get(self, request):
        report_filter = request.query_params.get(
            "filter", accountability.FILTER_ALL
        )
        if report_filter not in accountability.ACCOUNTABILITY_FILTERS:
            return Response(
                {
                    "code": "invalid_filter",
                    "message": (
                        "filter must be one of: "
                        + ", ".join(sorted(accountability.ACCOUNTABILITY_FILTERS))
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        rows = accountability.accountability_rows(
            request.user, report_filter=report_filter
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(rows, request)
        return paginator.get_paginated_response(
            AccountabilityLearnerSerializer(page, many=True).data
        )


class AssignedUserDetailView(APIView):
    """GET /api/v1/mentor/users/{user_id}/ — coaching view of one mentee.

    404 unless the user has an ACTIVE assignment to the caller.
    """

    permission_classes = [IsScrumMaster]

    @extend_schema(responses={200: AssignedUserDetailSerializer})
    def get(self, request, user_id):
        user = selectors.assigned_users_detail_queryset(request.user).filter(
            pk=user_id
        ).first()
        if user is None:
            raise NotFound("No user found.")

        recent_checkins = list(
            CheckIn.objects.filter(user=user).order_by("-report_date")[:RECENT_CHECKINS_LIMIT]
        )
        active_tasks = list(board_selectors.active_tasks_for_user(user))
        roadmap = goal_selectors.approved_roadmap_summary_for_user(user)

        payload = {
            "user": user,
            "goal": goal_selectors.goal_for_user(user),
            "roadmap": roadmap,
            "recent_checkins": recent_checkins,
            "active_tasks": active_tasks,
        }
        return Response(AssignedUserDetailSerializer(payload).data)


class MentorFollowUpsView(APIView):
    """GET/POST /api/v1/mentor/users/{user_id}/followups/ — private notes.

    404 unless `user_id` has an ACTIVE assignment to the caller. GET
    returns only the caller's own notes; POST always attributes the note
    to the caller. Reassignment revokes access via the assignment scope.
    """

    permission_classes = [IsScrumMaster]

    def _get_learner_or_404(self, request, user_id):
        learner = selectors.assigned_users_detail_queryset(request.user).filter(
            pk=user_id
        ).first()
        if learner is None:
            raise NotFound("No user found.")
        return learner

    @extend_schema(responses={200: FollowUpNoteReadSerializer(many=True)})
    def get(self, request, user_id):
        learner = self._get_learner_or_404(request, user_id)
        qs = selectors.followups_for_mentor(request.user, learner)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(
            FollowUpNoteReadSerializer(page, many=True).data
        )

    @extend_schema(
        request=FollowUpNoteWriteSerializer,
        responses={201: FollowUpNoteReadSerializer},
    )
    def post(self, request, user_id):
        learner = self._get_learner_or_404(request, user_id)
        serializer = FollowUpNoteWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        note = services.create_followup(
            author=request.user,
            user=learner,
            note=serializer.validated_data["note"],
        )
        return Response(
            FollowUpNoteReadSerializer(note).data,
            status=status.HTTP_201_CREATED,
        )


class AdminFollowUpListView(APIView):
    """GET /api/v1/admin/followups/ — every follow-up note, paginated.

    Filters: ?user=<uuid>, ?author=<uuid>. Admin-only platform-wide
    visibility; mentor endpoints never expose other mentors' notes.
    """

    permission_classes = [IsAdmin]

    @extend_schema(responses={200: FollowUpNoteReadSerializer(many=True)})
    def get(self, request):
        user_id = request.query_params.get("user")
        author_id = request.query_params.get("author")
        user = User.objects.filter(pk=user_id).first() if user_id else None
        author = User.objects.filter(pk=author_id).first() if author_id else None
        if (user_id and user is None) or (author_id and author is None):
            raise NotFound("No user found.")
        qs = selectors.followups_for_admin(user=user, author=author)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(
            FollowUpNoteReadSerializer(page, many=True).data
        )


class MentorActiveTasksView(APIView):
    """GET /api/v1/mentor/active-tasks/ — IN_PROGRESS tasks across mentees.

    Read-only accountability view; mentors cannot modify task status.
    """

    permission_classes = [IsScrumMaster]

    @extend_schema(responses={200: MentorTaskReadSerializer(many=True)})
    def get(self, request):
        qs = board_selectors.active_tasks_for_mentor(request.user)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(
            MentorTaskReadSerializer(page, many=True).data
        )
