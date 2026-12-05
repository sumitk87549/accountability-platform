from django.urls import path

from .views import BoardColumnDetailView, BoardColumnListView

urlpatterns = [
    path("", BoardColumnListView.as_view(), name="board-column-list"),
    path("<uuid:pk>/", BoardColumnDetailView.as_view(), name="board-column-detail"),
]
