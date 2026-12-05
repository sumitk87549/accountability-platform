import uuid

from django.db import IntegrityError
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.pagination import StandardPagination

from . import selectors, services
from .serializers import (
    CheckInReadSerializer,
    CheckInTodaySerializer,
    CheckInWriteSerializer,
)


def _report_date_param(request):
    raw = request.query_params.get("date")
    if raw is None:
        return None
    try:
        return serializers.DateField().to_internal_value(raw)
    except Exception as exc:
        raise ValidationError(
            {"date": ["Invalid date. Use YYYY-MM-DD."]}
        ) from exc


class CheckInListCreateView(APIView):
    """GET /api/v1/checkins/ — list reports (own / assigned / all by role).

    POST /api/v1/checkins/ — create a report for report_date.
    Filters: ?date=YYYY-MM-DD.
    """

    @extend_schema(responses={200: CheckInReadSerializer(many=True)})
    def get(self, request):
        qs = selectors.checkins_visible_to(
            request.user, report_date=_report_date_param(request)
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(
            CheckInReadSerializer(page, many=True).data
        )

    @extend_schema(
        request=CheckInWriteSerializer, responses={201: CheckInReadSerializer}
    )
    def post(self, request):
        serializer = CheckInWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        try:
            checkin = services.submit_checkin(user=request.user, data=data)
        except services.InvalidReportDate as exc:
            raise ValidationError({"report_date": [str(exc)]}) from exc
        except IntegrityError:
            return Response(
                {
                    "code": "checkin_exists",
                    "message": "A check-in already exists for this date.",
                },
                status=status.HTTP_409_CONFLICT,
            )
        return Response(CheckInReadSerializer(checkin).data, status=status.HTTP_201_CREATED)


class CheckInTodayView(APIView):
    """GET /api/v1/checkins/today/ — today's report or {"checkin": null}."""

    @extend_schema(responses={200: CheckInTodaySerializer})
    def get(self, request):
        checkin = selectors.checkins_for_user(
            request.user, report_date=services.today_for(request.user)
        ).first()
        return Response({"checkin": CheckInReadSerializer(checkin).data if checkin else None})


class CheckInDetailView(APIView):
    """GET/PATCH /api/v1/checkins/{id}/ — own report; mentors/admins read assigned/all."""

    @extend_schema(responses={200: CheckInReadSerializer})
    def get(self, request, pk: uuid.UUID):
        checkin = selectors.checkin_for_reader(request.user, pk)
        if checkin is None:
            raise NotFound("No check-in found.")
        return Response(CheckInReadSerializer(checkin).data)

    @extend_schema(
        request=CheckInWriteSerializer, responses={200: CheckInReadSerializer}
    )
    def patch(self, request, pk: uuid.UUID):
        checkin = selectors.checkin_for_user(request.user, pk)
        if checkin is None:
            raise NotFound("No check-in found.")
        serializer = CheckInWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            services.update_checkin(
                checkin=checkin, data=dict(serializer.validated_data)
            )
        except services.InvalidReportDate as exc:
            raise ValidationError({"report_date": [str(exc)]}) from exc
        except IntegrityError:
            return Response(
                {
                    "code": "checkin_exists",
                    "message": "A check-in already exists for this date.",
                },
                status=status.HTTP_409_CONFLICT,
            )
        return Response(CheckInReadSerializer(checkin).data)
