"""Create/update the Google SocialApp from environment variables.

allauth stores OAuth client credentials in the SocialApp table rather than
settings, so this command bridges env config -> DB. Idempotent.
"""

import os

from allauth.socialaccount.models import SocialApp
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Configure the Google OAuth SocialApp from GOOGLE_OAUTH_* env vars."

    def handle(self, *args, **options):
        client_id = os.environ.get("GOOGLE_OAUTH_CLIENT_ID", "").strip()
        secret = os.environ.get("GOOGLE_OAUTH_CLIENT_SECRET", "").strip()
        if not client_id or not secret:
            raise CommandError(
                "Set GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET first."
            )

        app, created = SocialApp.objects.update_or_create(
            provider="google",
            defaults={
                "name": "Google",
                "client_id": client_id,
                "secret": secret,
            },
        )
        self.stdout.write(
            f"{'Created' if created else 'Updated'} SocialApp 'google' (id={app.pk})"
        )
