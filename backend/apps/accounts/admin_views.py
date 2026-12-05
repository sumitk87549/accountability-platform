"""Admin-only user management endpoints (AGENTS.md §2/§6).

Every view declares IsAdmin explicitly; out-of-scope objects 404.
"""

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.checkins import selectors as checkin_selectors
from apps.checkins.serializers import CheckInReadSerializer
from apps.core.pagination import StandardPagination
from apps.core.permissions import IsAdmin
from apps.goals import selectors as goal_selectors
from apps.mentoring import selectors as mentoring_selectors
from apps.mentoring.models import MentorAssignment
from apps.mentoring.serializers import (
    AssignmentCreateSerializer,
    AssignmentEndSerializer,
    MentorAssignmentReadSerializer,
)

from .models import Role
from .serializers import AdminUserDetailSerializer, AdminUserSerializer

User = get_user_model()


def _get_user_or_404(pk) -> User:
    user = (
        mentoring_selectors.users_queryset().filter(pk=pk).first()
    )
    if user is None:
        raise NotFound("No user found.")
    return user


class AdminUserListView(APIView):
    """GET /api/v1/admin/users/ — all registered users, paginated.

    Filters: ?role=USER|SCRUM_MASTER|ADMIN, ?mentor=<uuid> (users with an
    active assignment to that mentor).
    """

    permission_classes = [IsAdmin]

    @extend_schema(responses={200: AdminUserSerializer(many=True)})
    def get(self, request):
        qs = mentoring_selectors.users_queryset()

        role = request.query_params.get("role")
        if role in dict(Role.choices):
            qs = qs.filter(role=role)

        mentor_id = request.query_params.get("mentor")
        if mentor_id:
            qs = qs.filter(
                mentor_assignments__mentor_id=mentor_id,
                mentor_assignments__ended_at__isnull=True,
            )

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(
            AdminUserSerializer(page, many=True).data
        )


class AdminUserDetailView(APIView):
    """GET /api/v1/admin/users/{id}/ — profile, goal, roadmap summary,
    active assignment and full assignment history."""

    permission_classes = [IsAdmin]

    @extend_schema(responses={200: AdminUserDetailSerializer})
    def get(self, request, pk):
        user = _get_user_or_404(pk)
        payload = {
            "user": user,
            "goal": goal_selectors.goal_for_user(user),
            "roadmap": goal_selectors.approved_roadmap_summary_for_user(user),
            "assignments": mentoring_selectors.assignment_history_for(user),
        }
        return Response(AdminUserDetailSerializer(payload).data)


class AdminUserCheckinsView(APIView):
    """GET /api/v1/admin/users/{id}/checkins/ — a user's report history."""

    permission_classes = [IsAdmin]

    @extend_schema(responses={200: CheckInReadSerializer(many=True)})
    def get(self, request, pk):
        user = _get_user_or_404(pk)
        qs = checkin_selectors.checkins_for_user(user)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(
            CheckInReadSerializer(page, many=True).data
        )


class AdminAssignmentListView(APIView):
    """GET /api/v1/admin/assignments/ — full assignment history, paginated.
    Filters: ?user=<uuid>, ?mentor=<uuid>."""

    permission_classes = [IsAdmin]

    @extend_schema(responses={200: MentorAssignmentReadSerializer(many=True)})
    def get(self, request):
        qs = (
            MentorAssignment.objects.select_related("user", "mentor", "created_by")
            .order_by("-started_at")
        )
        user_id = request.query_params.get("user")
        if user_id:
            qs = qs.filter(user_id=user_id)
        mentor_id = request.query_params.get("mentor")
        if mentor_id:
            qs = qs.filter(mentor_id=mentor_id)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(
            MentorAssignmentReadSerializer(page, many=True).data
        )


class AdminAssignmentCreateView(APIView):
    """POST /api/v1/admin/assignments/ — assign or reassign a mentor.

    Body: {user, mentor, reason?}. Delegates to the assign_mentor service,
    which closes any active assignment and opens a new historical row in
    one transaction. actor is always the requesting admin.
    """

    permission_classes = [IsAdmin]

    @extend_schema(
        request=AssignmentCreateSerializer,
        responses={201: MentorAssignmentReadSerializer},
    )
    def post(self, request):
        from apps.mentoring.services import assign_mentor

        serializer = AssignmentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        user = User.objects.filter(pk=data["user"]).first()
        mentor = User.objects.filter(pk=data["mentor"]).first()
        if user is None or mentor is None:
            raise NotFound("No user found.")

        try:
            assignment = assign_mentor(
                user=user,
                mentor=mentor,
                actor=request.user,
                reason=data.get("reason", ""),
            )
        except DjangoValidationError as exc:
            return Response(
                {
                    "code": "invalid_assignment",
                    "message": exc.messages[0] if exc.messages else "Invalid assignment.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            MentorAssignmentReadSerializer(assignment).data,
            status=status.HTTP_201_CREATED,
        )


class AdminAssignmentEndView(APIView):
    """POST /api/v1/admin/assignments/end/ — close a user's active
    assignment without opening a new one. Body: {user}."""

    permission_classes = [IsAdmin]

    @extend_schema(request=AssignmentEndSerializer, responses={200: None})
    def post(self, request):
        from apps.mentoring.services import end_active_assignment

        serializer = AssignmentEndSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(pk=serializer.validated_data["user"]).first()
        if user is None:
            raise NotFound("No user found.")
        ended = end_active_assignment(user=user, actor=request.user)
        return Response({"ended": ended})
