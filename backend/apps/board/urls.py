from django.urls import path

from .views import TaskDetailView, TaskListView, TaskSprintListView

urlpatterns = [
    path("", TaskListView.as_view(), name="task-list"),
    path("sprints/", TaskSprintListView.as_view(), name="task-sprints"),
    path("<uuid:pk>/", TaskDetailView.as_view(), name="task-detail"),
]
