"""Business logic for the chat app. Views stay thin (AGENTS.md §5)."""

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import Role
from apps.chat.models import Conversation, Message
from apps.mentoring.models import MentorAssignment

User = get_user_model()


def start_or_get_conversation(user, pace_partner) -> Conversation:
    """Return the active conversation for `user` ↔ `pace_partner`.

    Creates one if none exists (safe for concurrent calls via get-or-create
    inside a transaction).  Returns the existing active row.

    Raises ValueError if:
    - user is not a USER account,
    - pace_partner is not a SCRUM_MASTER account,
    - user and pace_partner are the same person,
    - the learner does NOT have an active MentorAssignment to the pace partner.
    """
    if user.role != Role.USER:
        raise ValueError("Only USER accounts can start a conversation.")
    if pace_partner.role != Role.SCRUM_MASTER:
        raise ValueError("Only SCRUM_MASTER accounts can be pace partners.")
    if user.pk == pace_partner.pk:
        raise ValueError("A user cannot be their own pace partner.")

    # ⛔️ NEW: learner must have an active MentorAssignment to the pace partner.
    has_active_assignment = MentorAssignment.objects.filter(
        user=user,
        mentor=pace_partner,
        ended_at__isnull=True,
    ).exists()
    if not has_active_assignment:
        raise ValueError(
            "Learner must have an active assignment to this pace partner "
            "before a conversation can be started."
        )

    with transaction.atomic():
        # Use select_for_update to guard against race conditions.
        # We look for an active (not ended) conversation in either direction.
        conv = (
            Conversation.objects.select_for_update()
            .filter(
                Q(user=user, pace_partner=pace_partner, ended_at__isnull=True)
                | Q(user=pace_partner, pace_partner=user, ended_at__isnull=True)
            )
            .first()
        )
        if conv is not None:
            return conv

        # No active conversation exists — create one.
        # The learner is `user`, the pace partner is `pace_partner`.
        try:
            conv = Conversation.objects.create(
                user=user,
                pace_partner=pace_partner,
                started_at=timezone.now(),
            )
        except IntegrityError:
            # Another request created the conversation concurrently;
            # return the existing active row instead of raising.
            conv = (
                Conversation.objects.select_for_update()
                .filter(
                    Q(user=user, pace_partner=pace_partner, ended_at__isnull=True)
                    | Q(user=pace_partner, pace_partner=user, ended_at__isnull=True)
                )
                .first()
            )
        return conv


def end_active_conversation(user) -> bool:
    """Set ended_at on the learner's active conversation, if any.

    Preserves all messages.  Safe to call when no active conversation exists;
    returns False in that case.
    """
    updated = (
        Conversation.objects.filter(user=user, ended_at__isnull=True)
        .update(ended_at=timezone.now())
    )
    return bool(updated)


def send_message(conversation, sender, body) -> Message:
    """Create a message in `conversation` from `sender`.

    Validation:
    - Conversation must be active (not ended).
    - `sender` must be either the learner or the currently assigned pace partner
      (verified via active MentorAssignment).
    - `body` must be non‑blank after stripping.

    Returns the created Message instance.
    Raises ValueError on validation failure.
    """
    if conversation.ended_at is not None:
        raise ValueError("Cannot send messages to an ended conversation.")

    # Verify sender is participant: learner or assigned pace partner.
    is_learner = sender.pk == conversation.user.pk
    is_mentor_with_active_assignment = False
    if not is_learner:
        from apps.mentoring.models import MentorAssignment as MA

        has = MA.objects.filter(
            user=conversation.user,
            mentor=sender,
            ended_at__isnull=True,
        ).exists()
        is_mentor_with_active_assignment = has

    if not (is_learner or is_mentor_with_active_assignment):
        raise ValueError(
            "Sender must be the conversation's learner or the assigned pace partner."
        )

    # Reject blank/whitespace-only bodies.
    if not body or not body.strip():
        raise ValueError("Message body cannot be blank.")

    message = Message.objects.create(
        conversation=conversation,
        sender=sender,
        body=body.strip(),
    )
    return message


def mark_conversation_read(conversation, user) -> None:
    """Update the corresponding participant's last read timestamp.

    Only the learner updates `user_last_read_at`; the pace partner updates
    `pace_partner_last_read_at`.  Unrelated users are silently ignored
    (no-op) — the caller at the API boundary should enforce permissions.
    """
    if conversation.user.pk == user.pk:
        conversation.user_last_read_at = timezone.now()
    else:
        # Must be the pace partner.
        conversation.pace_partner_last_read_at = timezone.now()
    conversation.save(
        update_fields=["user_last_read_at", "pace_partner_last_read_at", "updated_at"]
    )
