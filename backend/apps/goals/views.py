from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.ai import client as ai_client
from apps.ai import services as ai_services

from . import selectors, services
from .models import Roadmap, RoadmapStatus
from .serializers import (
    GoalSerializer,
    GoalWriteSerializer,
    ManualDraftSerializer,
    RoadmapDraftUpdateSerializer,
    RoadmapReviseSerializer,
    RoadmapSerializer,
)


class MyGoalView(APIView):
    """The authenticated user's own goal. No cross-user access: SCRUM_MASTER
    and ADMIN callers get their own goal or 404, per the established policy."""

    @extend_schema(responses={200: GoalSerializer})
    def get(self, request):
        goal = selectors.goal_for_user(request.user)
        if goal is None:
            raise NotFound("No goal found.")
        return Response(GoalSerializer(goal).data)

    @extend_schema(request=GoalWriteSerializer, responses={200: GoalSerializer})
    def patch(self, request):
        goal = selectors.goal_for_user(request.user)
        if goal is None:
            raise NotFound("No goal found.")
        serializer = GoalWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        services.update_goal(goal=goal, data=serializer.validated_data)
        return Response(GoalSerializer(goal).data)


class GoalCollectionView(APIView):
    """Create the authenticated user's goal (POST /api/v1/goals/)."""

    @extend_schema(
        request=GoalWriteSerializer,
        responses={201: GoalSerializer, 409: None},
    )
    def post(self, request):
        serializer = GoalWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            goal = services.create_goal(
                user=request.user, data=serializer.validated_data
            )
        except services.ActiveGoalExists:
            return Response(
                {
                    "code": "goal_already_exists",
                    "message": "You already have an active goal. Update it instead.",
                },
                status=status.HTTP_409_CONFLICT,
            )
        return Response(GoalSerializer(goal).data, status=status.HTTP_201_CREATED)


def _roadmap_error_response(exc) -> Response:
    if isinstance(exc, ai_client.OllamaUnavailable):
        return Response(
            {
                "code": "ollama_unavailable",
                "message": (
                    "The local AI service is not reachable. Make sure Ollama "
                    "is running, then try again."
                ),
            },
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    return Response(
        {
            "code": "roadmap_generation_failed",
            "message": (
                "The AI could not produce a valid roadmap this time. "
                "Please try again."
            ),
        },
        status=status.HTTP_502_BAD_GATEWAY,
    )


class GenerateRoadmapView(APIView):
    """POST /api/v1/roadmaps/generate/ — create or replace the caller's draft."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ai"

    @extend_schema(request=None, responses={200: RoadmapSerializer})
    def post(self, request):
        try:
            roadmap = services.generate_roadmap_for_user(user=request.user)
        except (ai_client.OllamaUnavailable, ai_services.RoadmapGenerationError) as exc:
            return _roadmap_error_response(exc)
        except services.NoActiveGoal:
            raise NotFound("No active goal found.") from None
        return Response(RoadmapSerializer(roadmap).data)


class ReviseRoadmapView(APIView):
    """POST /api/v1/roadmaps/revise/ — AI-revise the caller's approved
    roadmap from natural-language feedback, stored as a separate DRAFT.

    Scoped to request.user like every roadmap endpoint: mentors and
    admins cannot revise another learner's roadmap (they have no goal
    roadmap of their own here, and ids are never accepted).
    """

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ai"

    @extend_schema(request=RoadmapReviseSerializer, responses={200: RoadmapSerializer})
    def post(self, request):
        serializer = RoadmapReviseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            roadmap = services.revise_roadmap_for_user(
                user=request.user, feedback=serializer.validated_data["feedback"]
            )
        except (ai_client.OllamaUnavailable, ai_services.RoadmapGenerationError) as exc:
            return _roadmap_error_response(exc)
        except services.NoActiveGoal:
            raise NotFound("No active goal found.") from None
        except services.NoApprovedRoadmap:
            raise NotFound("No approved roadmap to revise.") from None
        return Response(RoadmapSerializer(roadmap).data)


class MyRoadmapView(APIView):
    """GET/PATCH /api/v1/roadmaps/me/ — the caller's own roadmap only."""

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="status",
                type=str,
                location=OpenApiParameter.QUERY,
                required=False,
                description=(
                    "Optional status filter. 'approved' returns the APPROVED "
                    "roadmap even when a DRAFT also exists; any other value "
                    "is rejected."
                ),
            )
        ],
        responses={200: RoadmapSerializer},
    )
    def get(self, request):
        status_filter = request.query_params.get("status")
        if status_filter is None:
            roadmap = selectors.current_roadmap_for_user(request.user)
        elif status_filter.lower() == RoadmapStatus.APPROVED.lower():
            roadmap = selectors.approved_roadmap_for_user(request.user)
        else:
            raise ValidationError({"status": "Unsupported status filter."})
        if roadmap is None:
            raise NotFound("No roadmap found.")
        return Response(RoadmapSerializer(roadmap).data)

    @extend_schema(
        request=RoadmapDraftUpdateSerializer, responses={200: RoadmapSerializer}
    )
    def patch(self, request):
        roadmap = selectors.draft_roadmap_for_user(request.user)
        if roadmap is None:
            raise NotFound("No draft roadmap found.")
        serializer = RoadmapDraftUpdateSerializer(
            data=request.data,
            context={
                "target_duration_days": roadmap.goal.target_duration_days
            },
        )
        serializer.is_valid(raise_exception=True)
        services.update_roadmap_draft(
            roadmap=roadmap, draft=serializer.validated_data["draft"]
        )
        return Response(RoadmapSerializer(roadmap).data)


class ManualRoadmapView(APIView):
    """POST/PUT /api/v1/roadmaps/manual/ — the learner's from-scratch builder.

    POST creates an empty manual DRAFT (409 when one already exists —
    the client offers resume/discard). PUT replaces the caller's draft
    content with relaxed structural validation; the full roadmap rules
    are enforced again at approval time. Scoped to request.user like
    every roadmap endpoint: mentors/admins can only ever touch their
    own draft, never a learner's.
    """

    @extend_schema(request=None, responses={201: RoadmapSerializer, 409: None})
    def post(self, request):
        try:
            roadmap = services.create_manual_roadmap_draft(user=request.user)
        except services.NoActiveGoal:
            raise NotFound("No active goal found.") from None
        except services.DraftRoadmapExists:
            return Response(
                {
                    "code": "roadmap_draft_exists",
                    "message": "You already have an unfinished roadmap draft.",
                },
                status=status.HTTP_409_CONFLICT,
            )
        return Response(
            RoadmapSerializer(roadmap).data, status=status.HTTP_201_CREATED
        )

    @extend_schema(request=ManualDraftSerializer, responses={200: RoadmapSerializer})
    def put(self, request):
        roadmap = selectors.draft_roadmap_for_user(request.user)
        if roadmap is None:
            raise NotFound("No draft roadmap found.")
        serializer = ManualDraftSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.update_roadmap_draft(
            roadmap=roadmap, draft=serializer.validated_data
        )
        return Response(RoadmapSerializer(roadmap).data)


class DiscardRoadmapView(APIView):
    """POST /api/v1/roadmaps/{id}/discard/ — abandon the caller's DRAFT."""

    @extend_schema(request=None, responses={204: None})
    def post(self, request, pk):
        roadmap = Roadmap.objects.filter(pk=pk, user=request.user).first()
        if roadmap is None:
            raise NotFound("No roadmap found.")
        try:
            services.discard_roadmap_draft(roadmap=roadmap)
        except services.RoadmapNotDraft:
            return Response(
                {
                    "code": "roadmap_not_draft",
                    "message": "Only draft roadmaps can be discarded.",
                },
                status=status.HTTP_409_CONFLICT,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class ApproveRoadmapView(APIView):
    """POST /api/v1/roadmaps/{id}/approve/ — materialize the caller's draft."""

    @extend_schema(request=None, responses={200: RoadmapSerializer})
    def post(self, request, pk):
        roadmap = Roadmap.objects.filter(pk=pk, user=request.user).first()
        if roadmap is None:
            raise NotFound("No roadmap found.")
        try:
            roadmap = services.approve_roadmap(roadmap=roadmap)
        except services.RoadmapAlreadyApproved:
            return Response(
                {
                    "code": "roadmap_already_approved",
                    "message": "This goal already has an approved roadmap.",
                },
                status=status.HTTP_409_CONFLICT,
            )
        except ai_services.RoadmapValidationError:
            return Response(
                {
                    "code": "invalid_draft",
                    "message": "The saved draft failed validation and cannot be approved.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(RoadmapSerializer(roadmap).data)
