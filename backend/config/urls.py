"""Root URL configuration."""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.core.views import HealthView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", HealthView.as_view(), name="health"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/admin/", include("apps.accounts.admin_urls")),
    path("api/v1/mentor/", include("apps.mentoring.urls")),
    path("api/v1/goals/", include("apps.goals.urls")),
    path("api/v1/roadmaps/", include("apps.goals.roadmap_urls")),
    path("api/v1/tasks/", include("apps.board.urls")),
    path("api/v1/board-columns/", include("apps.board.column_urls")),
    path("api/v1/checkins/", include("apps.checkins.urls")),
    path("api/v1/notifications/", include("apps.notifications.urls")),
    path("api/v1/chat/", include("apps.chat.urls")),
    path("accounts/", include("allauth.urls")),
]
