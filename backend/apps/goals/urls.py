from django.urls import path

from .views import GoalCollectionView, MyGoalView

urlpatterns = [
    path("", GoalCollectionView.as_view(), name="goal-collection"),
    path("me/", MyGoalView.as_view(), name="goal-me"),
]
