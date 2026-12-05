"""Notification centre + reminder preference endpoints.

Privacy (AGENTS.md §6): every endpoint is scoped to `request.user` —
there is deliberately no `?user=` param and no mentor/admin view of a
learner's private notifications.
"""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.pagination import StandardPagination

from . import selectors, services
from .serializers import (
    NotificationPreferenceSerializer,
    NotificationReadSerializer,
    UnreadCountSerializer,
)


class NotificationListView(APIView):
    """GET /api/v1/notifications/ — the caller's notifications, paginated.

    Filter: ?unread=1 for unread only.
    """

    @extend_schema(
        parameters=[
            {
                "name": "unread",
                "in": "query",
                "required": False,
                "schema": {"type": "string"},
            }
        ],
        responses={200: NotificationReadSerializer(many=True)},
    )
    def get(self, request):
        unread_only = request.query_params.get("unread") in ("1", "true")
        qs = selectors.notifications_for_user(request.user, unread_only=unread_only)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(
            NotificationReadSerializer(page, many=True).data
        )


class NotificationUnreadCountView(APIView):
    """GET /api/v1/notifications/unread-count/ — badge count."""

    @extend_schema(responses={200: UnreadCountSerializer})
    def get(self, request):
        return Response({"count": selectors.unread_count_for_user(request.user)})


class NotificationReadView(APIView):
    """POST /api/v1/notifications/{id}/read/ — mark one as read (idempotent)."""

    @extend_schema(request=None, responses={200: NotificationReadSerializer})
    def post(self, request, pk):
        notification = selectors.notification_for_user(request.user, pk)
        if notification is None:
            raise NotFound("No notification found.")
        services.mark_read(notification=notification)
        return Response(NotificationReadSerializer(notification).data)


class NotificationReadAllView(APIView):
    """POST /api/v1/notifications/read-all/ — mark every notification read."""

    @extend_schema(request=None, responses={200: UnreadCountSerializer})
    def post(self, request):
        services.mark_all_read(recipient=request.user)
        return Response({"count": 0})


class NotificationPreferenceView(APIView):
    """GET/PATCH /api/v1/notifications/preferences/ — reminder settings.

    GET provisions safe defaults on first access (Mon–Sat, 09:00,
    Asia/Kolkata, all categories on, not paused).
    """

    @extend_schema(responses={200: NotificationPreferenceSerializer})
    def get(self, request):
        return Response(
            NotificationPreferenceSerializer(
                services.preferences_for(request.user)
            ).data
        )

    @extend_schema(
        request=NotificationPreferenceSerializer,
        responses={200: NotificationPreferenceSerializer},
    )
    def patch(self, request):
        serializer = NotificationPreferenceSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        pref = services.update_preferences(
            user=request.user, data=dict(serializer.validated_data)
        )
        return Response(NotificationPreferenceSerializer(pref).data)


class NotificationPauseView(APIView):
    """POST /api/v1/notifications/preferences/pause/ — pause or resume.

    Body: {"paused": true|false}. A convenience wrapper over PATCH for the
    common "pause reminders" action.
    """

    @extend_schema(
        request=NotificationPreferenceSerializer,
        responses={200: NotificationPreferenceSerializer},
    )
    def post(self, request):
        paused = request.data.get("paused")
        if not isinstance(paused, bool):
            return Response(
                {
                    "code": "invalid_request",
                    "message": "paused must be a boolean.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        pref = services.update_preferences(user=request.user, data={"paused": paused})
        return Response(NotificationPreferenceSerializer(pref).data)
