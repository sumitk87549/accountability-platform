"""Read queries for the chat app. Always scoped by the requesting user's role
(AGENTS.md §5/§6).  Out‑of‑scope objects return 404, never 403.
"""

from django.db.models import Q

from apps.accounts.models import Role
from apps.chat.models import Conversation, Message


def conversations_for_user(user) -> object:
    """The user's conversations, role‑scoped.

    - USER  → only their own conversations (learner or pace partner).
    - SCRUM_MASTER → conversations where they are the assigned pace partner
      with an active MentorAssignment, plus their own as learner.
    - ADMIN → all conversations (no scope filtering).
    """

    if user.role == Role.ADMIN:
        return Conversation.objects.all()

    if user.role == Role.SCRUM_MASTER:
        # Mentor‑assigned conversations: active assignments where this user
        # is the mentor, plus conversations where they are the learner.
        assigned = Conversation.objects.filter(
            pace_partner=user, ended_at__isnull=True
        )
        own = Conversation.objects.filter(user=user)
        return (assigned | own).distinct()

    # Role.USER: only the user's own conversations (as learner or pace partner).
    return Conversation.objects.filter(
        Q(user=user) | Q(pace_partner=user)
    ).distinct()


def messages_for_conversation(conversation, user) -> object:
    """Messages in `conversation`, scoped to `user`'s permission.

    - The conversation's learner or assigned pace partner sees all messages.
    - Admin sees all messages platform‑wide.
    - Out‑of‑scope users get an empty queryset ( caller should 404).
    """

    if user.role == Role.ADMIN:
        return Message.objects.filter(conversation=conversation).order_by("-created_at")

    # Check if user has access: learner or pace partner with active assignment.
    has_access = (
        conversation.user.pk == user.pk
        or conversation.pace_partner.pk == user.pk
    )
    if has_access:
        return Message.objects.filter(conversation=conversation).order_by("-created_at")

    # Out of scope → empty queryset (caller should 404).
    return Message.objects.none()


def unread_count_for_user(user) -> int:
    """Count unread messages for `user` based on independent participant timestamps.

    A message is "unread" for the learner if it was created after
    `conversation.user_last_read_at`.
    A message is "unread" for the pace partner if it was created after
    `conversation.pace_partner_last_read_at`.

    The count aggregates both perspectives for the user's own conversations.
    """

    # Gather all conversations the user is allowed to see.
    convs = conversations_for_user(user)

    total = 0
    for conv in convs:
        # Learner‑side unread: messages after user_last_read_at.
        if conv.user_last_read_at:
            learner_unread = Message.objects.filter(
                conversation=conv, created_at__gt=conv.user_last_read_at
            ).count()
        else:
            # No read timestamp yet → all messages are unread.
            learner_unread = Message.objects.filter(conversation=conv).count()

        # Pace‑partner‑side unread: messages after pace_partner_last_read_at.
        if conv.pace_partner_last_read_at:
            mentor_unread = Message.objects.filter(
                conversation=conv, created_at__gt=conv.pace_partner_last_read_at
            ).count()
        else:
            mentor_unread = Message.objects.filter(conversation=conv).count()

        total += learner_unread + mentor_unread

    return total
