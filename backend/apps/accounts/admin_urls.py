from django.urls import path

from apps.accounts.admin_views import (
    AdminAssignmentCreateView,
    AdminAssignmentEndView,
    AdminAssignmentListView,
    AdminUserCheckinsView,
    AdminUserDetailView,
    AdminUserListView,
)
from apps.mentoring.views import (
    AdminFollowUpListView,
    AdminMentorListCreateView,
)

urlpatterns = [
    path("users/", AdminUserListView.as_view(), name="admin-users"),
    path("users/<uuid:pk>/", AdminUserDetailView.as_view(), name="admin-user-detail"),
    path(
        "users/<uuid:pk>/checkins/",
        AdminUserCheckinsView.as_view(),
        name="admin-user-checkins",
    ),
    path("mentors/", AdminMentorListCreateView.as_view(), name="admin-mentors"),
    path(
        "followups/",
        AdminFollowUpListView.as_view(),
        name="admin-followups",
    ),
    path("assignments/", AdminAssignmentListView.as_view(), name="admin-assignments"),
    path(
        "assignments/create/",
        AdminAssignmentCreateView.as_view(),
        name="admin-assignment-create",
    ),
    path(
        "assignments/end/",
        AdminAssignmentEndView.as_view(),
        name="admin-assignment-end",
    ),
]
