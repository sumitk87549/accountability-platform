from django.urls import path

from .views import (
    ApproveRoadmapView,
    DiscardRoadmapView,
    GenerateRoadmapView,
    ManualRoadmapView,
    MyRoadmapView,
    ReviseRoadmapView,
)

urlpatterns = [
    path("generate/", GenerateRoadmapView.as_view(), name="roadmap-generate"),
    path("revise/", ReviseRoadmapView.as_view(), name="roadmap-revise"),
    path("manual/", ManualRoadmapView.as_view(), name="roadmap-manual"),
    path("me/", MyRoadmapView.as_view(), name="roadmap-me"),
    path("<uuid:pk>/approve/", ApproveRoadmapView.as_view(), name="roadmap-approve"),
    path("<uuid:pk>/discard/", DiscardRoadmapView.as_view(), name="roadmap-discard"),
]
