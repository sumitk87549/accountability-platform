from django.urls import path

from . import csrf as csrf_views
from .views import LoginView, LogoutView, MeView, SignupView

urlpatterns = [
    path("signup/", SignupView.as_view(), name="auth-signup"),
    path("login/", LoginView.as_view(), name="auth-login"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("me/", MeView.as_view(), name="auth-me"),
    path("csrf/", csrf_views.csrf_token, name="auth-csrf"),
]
