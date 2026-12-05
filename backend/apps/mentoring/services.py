"""Business logic for mentor assignments. Views must stay thin (AGENTS.md §5)."""

import secrets

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Role
from apps.chat.services import end_active_conversation, start_or_get_conversation

from .models import FollowUpNote, MentorAssignment, MentorProfile

User = get_user_model()
def _ensure_mentor(mentor) -> None:
    if mentor.role != Role.SCRUM_MASTER:
        raise ValidationError("Assigned mentor must have the SCRUM_MASTER role.")
    if not MentorProfile.objects.filter(user=mentor).exists():
        raise ValidationError("Mentor has no MentorProfile.")


@transaction.atomic
def assign_mentor(*, user, mentor, actor=None, reason="") -> MentorAssignment:
    """
    Assign `mentor` to `user`. Closes any active assignment and opens a new
    one in a single transaction. History rows are never overwritten.
    """
    _ensure_mentor(mentor)
    if user.role != Role.USER:
        raise ValidationError("Only USER accounts can be assigned a mentor.")
    if user.pk == mentor.pk:
        raise ValidationError("A user cannot be their own mentor.")

    now = timezone.now()
    # End any existing active conversation before reassigning.
    end_active_conversation(user)
    MentorAssignment.objects.filter(user=user, ended_at__isnull=True).update(
        ended_at=now
    )
    assignment = MentorAssignment.objects.create(
        user=user, mentor=mentor, started_at=now, reason=reason, created_by=actor
    )
    # Initialize the chat conversation for the new assignment.
    try:
        start_or_get_conversation(user=user, pace_partner=mentor)
    except ValueError:
        # Assignment lifecycle should never fail because of chat;
        # the conversation can be created on-demand via the chat API.
        pass
    return assignment


@transaction.atomic
def end_active_assignment(*, user, actor=None) -> bool:
    """Close the user's active assignment, if any. Returns True if one closed."""
    updated = MentorAssignment.objects.filter(user=user, ended_at__isnull=True).update(
        ended_at=timezone.now()
    )
    # End the active conversation so the former pace partner loses access.
    try:
        end_active_conversation(user)
    except ValueError:
        pass
    return bool(updated)


@transaction.atomic
def create_scrum_master(
    *, email: str, first_name: str = "", last_name: str = "", actor=None
) -> tuple[User, str]:
    """
    Admin-only mentor provisioning (AGENTS.md §2 — no public mentor signup).

    Returns (user, temporary_password). The generated password is returned
    once to the admin caller so it can be shared out-of-band; it is never
    logged or stored in plaintext. There is no forced password-change flow
    yet — tracked as a known limitation.
    """
    temporary_password = secrets.token_urlsafe(12)
    user = User.objects.create_user(
        email=email,
        password=temporary_password,
        role=Role.SCRUM_MASTER,
        first_name=first_name,
        last_name=last_name,
    )
    MentorProfile.objects.create(user=user)
    return user, temporary_password


def create_followup(*, author, user, note: str) -> FollowUpNote:
    """Record a scrum master's private follow-up note for a learner.

    Callers must have verified the ACTIVE assignment; author is always the
    requesting scrum master (never client-supplied). The learner gets a
    generic in-app notification — the note text itself stays private to
    the author (AGENTS.md §6).
    """
    from apps.notifications.models import NotificationType
    from apps.notifications.services import notify

    followup = FollowUpNote.objects.create(user=user, author=author, note=note)
    transaction.on_commit(
        lambda: notify(
            recipient=user,
            type=NotificationType.FOLLOWUP_NOTE,
            title="Your pace partner left you a note",
            message=(
                f"{author.get_full_name() or author.email} added a "
                "follow-up note about your progress. Check in when you can."
            ),
            link="/dashboard",
            dedupe_key=f"followup:{followup.pk}",
        )
    )
    return followup
