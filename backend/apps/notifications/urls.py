from django.urls import path

from .views import (
    NotificationListView,
    NotificationPauseView,
    NotificationPreferenceView,
    NotificationReadAllView,
    NotificationReadView,
    NotificationUnreadCountView,
)

urlpatterns = [
    path("", NotificationListView.as_view(), name="notification-list"),
    path("unread-count/", NotificationUnreadCountView.as_view(), name="notification-unread-count"),
    path("read-all/", NotificationReadAllView.as_view(), name="notification-read-all"),
    path(
        "preferences/",
        NotificationPreferenceView.as_view(),
        name="notification-preferences",
    ),
    path(
        "preferences/pause/",
        NotificationPauseView.as_view(),
        name="notification-preferences-pause",
    ),
    path("<uuid:pk>/read/", NotificationReadView.as_view(), name="notification-read"),
]
