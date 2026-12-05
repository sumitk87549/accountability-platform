from django.urls import path

from .views import (
    AssignedUserDetailView,
    AssignedUsersView,
    MentorActiveTasksView,
    MentorDashboardSummaryView,
    MentorFollowUpsView,
)

urlpatterns = [
    path("dashboard/", MentorDashboardSummaryView.as_view(), name="mentor-dashboard"),
    path("assigned-users/", AssignedUsersView.as_view(), name="mentor-assigned-users"),
    path(
        "users/<uuid:user_id>/",
        AssignedUserDetailView.as_view(),
        name="mentor-user-detail",
    ),
    path(
        "users/<uuid:user_id>/followups/",
        MentorFollowUpsView.as_view(),
        name="mentor-user-followups",
    ),
    path("active-tasks/", MentorActiveTasksView.as_view(), name="mentor-active-tasks"),
]
