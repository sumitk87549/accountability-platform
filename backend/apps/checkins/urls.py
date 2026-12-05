from django.urls import path

from .views import CheckInDetailView, CheckInListCreateView, CheckInTodayView

urlpatterns = [
    path("", CheckInListCreateView.as_view(), name="checkin-list"),
    path("today/", CheckInTodayView.as_view(), name="checkin-today"),
    path("<uuid:pk>/", CheckInDetailView.as_view(), name="checkin-detail"),
]
