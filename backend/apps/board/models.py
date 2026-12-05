from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from apps.core.models import BaseModel


class BoardColumnColor(models.TextChoices):
    """Restrained accent palette — keys map to design tokens in the UI."""

    SLATE = "slate", _("Slate")
    BLUE = "blue", _("Blue")
    GREEN = "green", _("Green")
    AMBER = "amber", _("Amber")
    RED = "red", _("Red")
    VIOLET = "violet", _("Violet")
    PINK = "pink", _("Pink")


DEFAULT_COLUMN_COLORS = (
    BoardColumnColor.SLATE,
    BoardColumnColor.BLUE,
    BoardColumnColor.GREEN,
)


class BoardColumn(BaseModel):
    """One column of a learner's task board (Jira-style workflow stage).

    Columns belong to a learner (`owner`), not to a roadmap — a board is
    the learner's whole approved plan across goals. `position` defines
    visual order and, together with `is_done`, derives the task's legacy
    `status` (first column -> TODO, done column -> DONE, else
    IN_PROGRESS) so downstream reporting keeps working.
    """

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="board_columns",
    )
    name = models.CharField(max_length=60)
    color = models.CharField(
        max_length=10,
        choices=BoardColumnColor.choices,
        default=BoardColumnColor.SLATE,
    )
    position = models.PositiveIntegerField()
    is_done = models.BooleanField(default=False)

    class Meta:
        ordering = ["position", "created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "name"],
                name="unique_column_name_per_owner",
            ),
            # At most one completion column per board.
            models.UniqueConstraint(
                fields=["owner"],
                condition=Q(is_done=True),
                name="one_done_column_per_owner",
            ),
        ]
        indexes = [
            models.Index(fields=["owner", "position"]),
        ]

    def __str__(self):
        return f"BoardColumn({self.owner_id}: {self.name})"
