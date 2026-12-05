from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.core.models import BaseModel


class MentorProfile(BaseModel):
    """Profile data for users with the SCRUM_MASTER role."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="mentor_profile",
    )
    bio = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["user__email"]

    def __str__(self):
        return f"MentorProfile({self.user.email})"


class MentorAssignment(BaseModel):
    """
    History table: which scrum master is/was assigned to which user.
    At most one ACTIVE row (ended_at IS NULL) per user — enforced by a
    partial unique constraint at the DB level (AGENTS.md §7).
    Switching = close the current row + open a new one in one transaction.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="mentor_assignments",
    )
    mentor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="mentor_assignments_given",
    )
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)
    reason = models.CharField(max_length=255, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assignments_created",
    )

    class Meta:
        ordering = ["-started_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=Q(ended_at__isnull=True),
                name="one_active_assignment_per_user",
            ),
            models.CheckConstraint(
                condition=~Q(mentor=F("user")),
                name="mentor_assignment_not_self",
                violation_error_message="A user cannot be their own mentor.",
            ),
        ]
        indexes = [
            models.Index(fields=["mentor", "ended_at"]),
        ]

    @property
    def is_active(self) -> bool:
        return self.ended_at is None

    def __str__(self):
        state = "active" if self.is_active else "ended"
        return f"{self.user.email} -> {self.mentor.email} ({state})"


class FollowUpNote(BaseModel):
    """A scrum master's private follow-up note about an assigned learner.

    Privacy (AGENTS.md §6): a scrum master only ever sees their OWN notes
    (author=request.user) for learners with an ACTIVE assignment to them.
    Reassignment revokes access because the learner scope ends. Admins see
    all notes via the admin endpoint. Notes are never shared between
    scrum masters.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="followup_notes",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="followup_notes_written",
    )
    note = models.TextField()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "author", "-created_at"]),
        ]

    def __str__(self):
        return f"FollowUpNote({self.author.email} -> {self.user.email})"
