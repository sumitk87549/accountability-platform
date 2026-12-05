"""Chat models: Conversation and Message for Learner ↔ Pace Partner 1:1."""
from django.db import models

from apps.accounts.models import User
from apps.core.models import BaseModel


class Conversation(BaseModel):
    """One active conversation between a learner and their assigned Pace Partner.

    Constraint: at most one active conversation per learner (ended_at IS NULL).
    Learner and pace partner cannot be the same user.
    History is preserved: when an assignment ends, ended_at is set but rows are never deleted.
    """

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="conversations",
        verbose_name="learner",
    )
    pace_partner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="conversations_given",
        verbose_name="pace partner",
    )
    started_at = models.DateTimeField(default=models.functions.Now())
    ended_at = models.DateTimeField(null=True, blank=True)
    user_last_read_at = models.DateTimeField(null=True, blank=True)
    pace_partner_last_read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(ended_at__isnull=True),
                name="one_active_conversation_per_user",
            ),
            models.CheckConstraint(
                condition=~models.Q(user_id=models.F("pace_partner_id")),
                name="conversation_not_self",
            ),
        ]
        indexes = [
            models.Index(fields=["pace_partner", "ended_at"]),
            models.Index(fields=["user", "ended_at"]),
        ]

    def __str__(self) -> str:
        return f"Conversation({self.user.email} ↔ {self.pace_partner.email})"


class Message(BaseModel):
    """Append-only message within a conversation.

    Ordering: newest first (most recent at top), matching the inbox pattern.
    No edit/delete in this phase — purely append-only.
    """

    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
        verbose_name="conversation",
    )
    sender = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="sent_messages",
        verbose_name="sender",
    )
    body = models.TextField()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["conversation", "-created_at"]),
        ]

    def __str__(self) -> str:
        return f"Message({self.id}: {self.body[:40]}…)"
