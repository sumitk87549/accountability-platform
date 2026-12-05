from django.conf import settings
from django.db import models

from apps.core.models import BaseModel


class CheckIn(BaseModel):
    """A user's periodic accountability report (AGENTS.md §1).

    One report per user per report_date — enforced at the DB level.
    Late submissions for past dates are allowed; future dates are not
    (validated in the service layer).
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="checkins",
    )
    report_date = models.DateField(db_index=True)
    yesterday_accomplishments = models.TextField()
    today_plan = models.TextField()
    blockers = models.TextField(blank=True, default="")
    proof_url = models.URLField(max_length=2048, blank=True, default="")

    class Meta:
        ordering = ["-report_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "report_date"],
                name="one_checkin_per_user_per_date",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "report_date"]),
        ]

    def __str__(self):
        return f"CheckIn({self.user.email}, {self.report_date})"
