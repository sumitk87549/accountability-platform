import uuid

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.board.models import BoardColumn
from apps.core.pagination import StandardPagination
from apps.goals.models import RoadmapTaskStatus

from . import selectors, services
from .serializers import (
    BoardColumnSerializer,
    BoardColumnUpdateSerializer,
    BoardColumnWriteSerializer,
    SprintOptionSerializer,
    TaskCreateSerializer,
    TaskReadSerializer,
    TaskUpdateSerializer,
)


def _parse_uuid(value, param_name):
    try:
        return uuid.UUID(str(value))
    except (ValueError, AttributeError, TypeError):
        raise ValidationError(
            {"code": "invalid_param", "message": f"Invalid {param_name}."}
        ) from None


def _learner_param(request):
    """Resolve `?user=<uuid>` to a User or None (defaults to caller)."""
    user_param = request.query_params.get("user")
    if user_param is None:
        return None
    learner = User.objects.filter(pk=_parse_uuid(user_param, "user")).first()
    if learner is None:
        raise NotFound("No board found.")
    return learner


def _column_error(exc):
    """Map column service errors to the consistent error shape."""
    if isinstance(exc, services.ColumnNameTaken):
        return {"code": "column_name_taken", "message": str(exc)}
    if isinstance(exc, services.ColumnNotEmpty):
        return {"code": "column_not_empty", "message": str(exc)}
    if isinstance(exc, services.ColumnProtected):
        return {"code": "column_protected", "message": str(exc)}
    if isinstance(exc, services.ColumnOwnerMismatch):
        return {"code": "invalid_column", "message": str(exc)}
    return {"code": "invalid_request", "message": str(exc)}


def _resolve_column(column_id):
    if column_id is None:
        return None
    column = BoardColumn.objects.filter(pk=column_id).first()
    if column is None:
        raise ValidationError({"code": "invalid_column", "message": "No such board column."})
    return column


class TaskListView(APIView):
    """GET /api/v1/tasks/ — board tasks the caller may see.

    Defaults to the caller's own board; `?user=<uuid>` selects another
    learner's board (assigned scrum masters + admins only — out-of-scope
    learners 404). Filters: ?sprint=<uuid>, ?status=<STATUS>,
    ?column=<uuid>.

    POST creates a task on an APPROVED roadmap sprint; ownership is
    derived from the sprint, never from the client. `column` optionally
    picks the board column (defaults to the first column).
    """

    @extend_schema(
        parameters=[
            {
                "name": "user",
                "in": "query",
                "required": False,
                "schema": {"type": "string", "format": "uuid"},
            },
            {
                "name": "sprint",
                "in": "query",
                "required": False,
                "schema": {"type": "string", "format": "uuid"},
            },
            {
                "name": "status",
                "in": "query",
                "required": False,
                "schema": {"type": "string"},
            },
            {
                "name": "column",
                "in": "query",
                "required": False,
                "schema": {"type": "string", "format": "uuid"},
            },
        ],
        responses={200: TaskReadSerializer(many=True)},
    )
    def get(self, request):
        sprint_id = request.query_params.get("sprint")
        task_status = request.query_params.get("status")
        column_id = request.query_params.get("column")

        parsed_sprint = None
        if sprint_id is not None:
            try:
                parsed_sprint = uuid.UUID(sprint_id)
            except (ValueError, AttributeError):
                parsed_sprint = uuid.UUID(int=0)  # matches nothing

        if task_status is not None and task_status not in dict(RoadmapTaskStatus.choices):
            task_status = None

        parsed_column = None
        if column_id is not None:
            try:
                parsed_column = uuid.UUID(column_id)
            except (ValueError, AttributeError):
                parsed_column = uuid.UUID(int=0)  # matches nothing

        learner = _learner_param(request)

        qs = selectors.tasks_for_actor(
            request.user,
            learner=learner,
            sprint_id=parsed_sprint,
            status=task_status,
            column_id=parsed_column,
        )
        if qs is None:
            raise NotFound("No board found.")

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(TaskReadSerializer(page, many=True).data)

    @extend_schema(request=TaskCreateSerializer, responses={201: TaskReadSerializer})
    def post(self, request):
        serializer = TaskCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sprint = selectors.sprint_for_actor(request.user, serializer.validated_data["sprint"])
        if sprint is None:
            raise NotFound("No sprint found.")
        data = dict(serializer.validated_data)
        column = _resolve_column(data.pop("column", None))
        try:
            task = services.create_task(
                sprint=sprint,
                data=data,
                actor=request.user,
                column=column,
            )
        except (services.ColumnOwnerMismatch, ValueError) as exc:
            raise ValidationError(_column_error(exc)) from exc
        return Response(TaskReadSerializer(task).data, status=status.HTTP_201_CREATED)


class TaskSprintListView(APIView):
    """GET /api/v1/tasks/sprints/ — sprints on the visible APPROVED roadmap.

    Same `?user=<uuid>` scoping as the task list: learners see their own
    approved roadmap's sprints (including weeks with zero tasks);
    assigned scrum masters and admins may pass `?user=`.
    """

    @extend_schema(
        parameters=[
            {
                "name": "user",
                "in": "query",
                "required": False,
                "schema": {"type": "string", "format": "uuid"},
            }
        ],
        responses={200: SprintOptionSerializer(many=True)},
    )
    def get(self, request):
        learner = _learner_param(request)

        qs = selectors.sprints_for_actor(request.user, learner=learner)
        if qs is None:
            raise NotFound("No board found.")
        return Response(SprintOptionSerializer(qs, many=True).data)


class TaskDetailView(APIView):
    """GET/PATCH /api/v1/tasks/{id}/ — a task on a board the caller may manage."""

    @extend_schema(responses={200: TaskReadSerializer})
    def get(self, request, pk):
        task = selectors.task_for_actor(request.user, pk)
        if task is None:
            raise NotFound("No task found.")
        return Response(TaskReadSerializer(task).data)

    @extend_schema(request=TaskUpdateSerializer, responses={200: TaskReadSerializer})
    def patch(self, request, pk):
        task = selectors.task_for_actor(request.user, pk)
        if task is None:
            raise NotFound("No task found.")
        # `status` is derived from the board column now — reject the old
        # write field loudly instead of silently ignoring it.
        if "status" in request.data:
            return Response(
                {
                    "code": "field_not_writable",
                    "message": (
                        "Task status is derived from its board column. "
                        "Send 'column' to move the task instead."
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = TaskUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        column = _resolve_column(data.pop("column", None))
        if column is not None:
            accessible = selectors.column_for_actor(request.user, column.pk)
            if accessible is None:
                raise NotFound("No board column found.")
            data["column"] = column
        try:
            services.update_task(
                task=task,
                data=data,
                actor=request.user,
            )
        except (services.ColumnOwnerMismatch, ValueError) as exc:
            return Response(_column_error(exc), status=status.HTTP_400_BAD_REQUEST)
        return Response(TaskReadSerializer(task).data)


class BoardColumnListView(APIView):
    """GET/POST /api/v1/board-columns/ — a learner's board columns.

    Same `?user=<uuid>` scoping as the task list. GET provisions the
    default To Do / In Progress / Done columns on first access.
    """

    @extend_schema(
        parameters=[
            {
                "name": "user",
                "in": "query",
                "required": False,
                "schema": {"type": "string", "format": "uuid"},
            }
        ],
        responses={200: BoardColumnSerializer(many=True)},
    )
    def get(self, request):
        learner = _learner_param(request)
        qs = selectors.columns_for_actor(request.user, learner=learner)
        if qs is None:
            raise NotFound("No board found.")
        return Response(BoardColumnSerializer(qs, many=True).data)

    @extend_schema(
        request=BoardColumnWriteSerializer,
        responses={201: BoardColumnSerializer},
    )
    def post(self, request):
        learner = _learner_param(request)
        serializer = BoardColumnWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        owner = learner if learner is not None else request.user
        # A non-learner actor without ?user= has no board of their own.
        if not selectors.can_access_learner(request.user, owner):
            raise NotFound("No board found.")
        try:
            column = services.create_column(
                owner=owner,
                name=serializer.validated_data["name"],
                color=serializer.validated_data["color"],
                actor=request.user,
            )
        except (services.ColumnNameTaken, ValueError) as exc:
            raise ValidationError(_column_error(exc)) from exc
        return Response(
            BoardColumnSerializer(column).data,
            status=status.HTTP_201_CREATED,
        )


class BoardColumnDetailView(APIView):
    """PATCH/DELETE /api/v1/board-columns/{id}/ — column owner-scoped."""

    @extend_schema(
        request=BoardColumnUpdateSerializer,
        responses={200: BoardColumnSerializer},
    )
    def patch(self, request, pk):
        column = selectors.column_for_actor(request.user, pk)
        if column is None:
            raise NotFound("No board column found.")
        serializer = BoardColumnUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        if "position" in data:
            data["position"] = int(data["position"])
        try:
            services.update_column(column=column, data=data)
        except (services.ColumnNameTaken, ValueError) as exc:
            raise ValidationError(_column_error(exc)) from exc
        column.refresh_from_db()
        return Response(BoardColumnSerializer(column).data)

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        column = selectors.column_for_actor(request.user, pk)
        if column is None:
            raise NotFound("No board column found.")
        try:
            services.delete_column(column=column)
        except (
            services.ColumnNotEmpty,
            services.ColumnProtected,
        ) as exc:
            return Response(_column_error(exc), status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_204_NO_CONTENT)
