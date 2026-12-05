"""allauth adapter hooks.

New users signing up via Google get the default USER role. Role elevation
(SCRUM_MASTER/ADMIN) only happens through internal admin/seed flows —
never via self-service signup.
"""

from allauth.account.adapter import DefaultAccountAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter

from .models import Role


class AccountAdapter(DefaultAccountAdapter):
    def is_open_for_signup(self, request):
        return True


class SocialAccountAdapter(DefaultSocialAccountAdapter):
    def populate_user(self, request, sociallogin, data):
        user = super().populate_user(request, sociallogin, data)
        # populate_user may create an unsaved instance; role defaults to USER
        # on the model, so nothing extra is needed here.
        return user

    def pre_social_login(self, request, sociallogin):
        # Guarantee the default role is applied for brand-new social users.
        if sociallogin.is_existing:
            return
        user = sociallogin.user
        if user.pk is None and not getattr(user, "role", None):
            user.role = Role.USER
        return super().pre_social_login(request, sociallogin)
