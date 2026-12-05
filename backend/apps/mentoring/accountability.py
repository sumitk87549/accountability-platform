"""Scrum Master accountability dashboard: read model + attention rules.

Everything here is deterministic and based on existing CheckIn /
RoadmapTask / MentorAssignment data — no AI scoring (feature spec §3).
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from django.db.models import Count, Max, Q
from django.utils import timezone

from apps.checkins.models import CheckIn
from apps.goals.models import RoadmapStatus, RoadmapTaskStatus

from .selectors import assigned_users_for

# --- Tunables (transparent rules; change here, not scattered) ---
# A learner with no check-in dated within this many days is "no recent
# check-in". A missed *today* report is tracked separately.
RECENT_CHECKIN_STALE_DAYS = 3
# A learner with open tasks whose board rows haven't been touched in this
# many days is flagged for stale task progress.
STALE_TASK_PROGRESS_DAYS = 7

FILTER_ALL = "all"
FILTER_REPORTED = "reported"
FILTER_PENDING = "pending"
FILTER_BLOCKERS = "blockers"
FILTER_ATTENTION = "attention"
ACCOUNTABILITY_FILTERS = {
    FILTER_ALL,
    FILTER_REPORTED,
    FILTER_PENDING,
    FILTER_BLOCKERS,
    FILTER_ATTENTION,
}

# Machine-readable attention reasons (stable strings for the API/UI).
REASON_MISSED_TODAY = "missed_today_report"
REASON_BLOCKERS = "reported_blockers"
REASON_NO_RECENT_CHECKIN = "no_recent_checkin"
REASON_STALE_TASKS = "no_recent_task_progress"

_TASK_PATH = "roadmaps__sprints__tasks"
_APPROVED = Q(roadmaps__status=RoadmapStatus.APPROVED)


@dataclass
class AccountabilityRow:
    """One evaluated learner row for the dashboard list."""

    user: object
    today_checkin: CheckIn | None
    last_checkin_date: date | None
    last_activity_at: datetime | None
    tasks_todo: int = 0
    tasks_in_progress: int = 0
    tasks_done: int = 0
    open_tasks: int = 0
    total_tasks: int = 0
    last_task_update: datetime | None = None
    attention_reasons: list = field(default_factory=list)

    @property
    def needs_attention(self) -> bool:
        return bool(self.attention_reasons)


def today_local() -> date:
    """'Today' in the configured Django timezone (TIME_ZONE)."""
    return timezone.localdate()


def attention_reasons(
    *,
    today_checkin: CheckIn | None,
    last_checkin_date: date | None,
    last_checkin_at: datetime | None,
    open_tasks: int,
    total_tasks: int,
    last_task_update: datetime | None,
    today: date,
    now: datetime,
) -> list:
    """Deterministic needs-attention rules (spec §3).

    - missed_today_report: no check-in dated today (server-local date).
    - reported_blockers: today's report has non-blank blockers.
    - no_recent_checkin: last report is older than
      RECENT_CHECKIN_STALE_DAYS days (or the learner never reported).
    - no_recent_task_progress: the learner has open tasks on an approved
      roadmap and no task row was touched within STALE_TASK_PROGRESS_DAYS.
      Only evaluated when task data exists (total_tasks > 0).
    """
    reasons = []
    if today_checkin is None:
        reasons.append(REASON_MISSED_TODAY)
    elif today_checkin.blockers.strip():
        reasons.append(REASON_BLOCKERS)

    stale_checkin_cutoff = today - timedelta(days=RECENT_CHECKIN_STALE_DAYS)
    if last_checkin_date is None or last_checkin_date <= stale_checkin_cutoff:
        reasons.append(REASON_NO_RECENT_CHECKIN)

    if (
        total_tasks > 0
        and open_tasks > 0
        and last_task_update is not None
        and last_task_update < now - timedelta(days=STALE_TASK_PROGRESS_DAYS)
    ):
        reasons.append(REASON_STALE_TASKS)

    return reasons


def _annotated_users(mentor):
    return (
        assigned_users_for(mentor)
        .prefetch_related("goals")
        .annotate(
            _last_checkin_at=Max("checkins__created_at"),
            _last_checkin_date=Max("checkins__report_date"),
            _tasks_todo=Count(
                _TASK_PATH,
                filter=_APPROVED
                & Q(**{f"{_TASK_PATH}__status": RoadmapTaskStatus.TODO}),
                distinct=True,
            ),
            _tasks_in_progress=Count(
                _TASK_PATH,
                filter=_APPROVED
                & Q(**{f"{_TASK_PATH}__status": RoadmapTaskStatus.IN_PROGRESS}),
                distinct=True,
            ),
            _tasks_done=Count(
                _TASK_PATH,
                filter=_APPROVED
                & Q(**{f"{_TASK_PATH}__status": RoadmapTaskStatus.DONE}),
                distinct=True,
            ),
            _total_tasks=Count(
                _TASK_PATH,
                filter=_APPROVED,
                distinct=True,
            ),
            _last_task_update=Max(
                f"{_TASK_PATH}__updated_at",
                filter=_APPROVED,
            ),
        )
    )


def _build_rows(mentor, today: date, now: datetime) -> list:
    users = list(_annotated_users(mentor))
    if not users:
        return []
    today_checkins = {
        c.user_id: c
        for c in CheckIn.objects.filter(
            user_id__in=[u.pk for u in users], report_date=today
        )
    }
    rows = []
    for user in users:
        today_checkin = today_checkins.get(user.pk)
        last_checkin_date = user._last_checkin_date
        last_checkin_at = user._last_checkin_at
        open_tasks = user._tasks_todo + user._tasks_in_progress
        candidates = [d for d in (last_checkin_at, user._last_task_update) if d]
        last_activity_at = max(candidates) if candidates else None
        row = AccountabilityRow(
            user=user,
            today_checkin=today_checkin,
            last_checkin_date=last_checkin_date,
            last_activity_at=last_activity_at,
            tasks_todo=user._tasks_todo,
            tasks_in_progress=user._tasks_in_progress,
            tasks_done=user._tasks_done,
            open_tasks=open_tasks,
            total_tasks=user._total_tasks,
            last_task_update=user._last_task_update,
        )
        row.attention_reasons = attention_reasons(
            today_checkin=today_checkin,
            last_checkin_date=last_checkin_date,
            last_checkin_at=last_checkin_at,
            open_tasks=open_tasks,
            total_tasks=user._total_tasks,
            last_task_update=user._last_task_update,
            today=today,
            now=now,
        )
        row.user = user  # carries _last_checkin_at for the serializer
        rows.append(row)
    return rows


def _matches(row: AccountabilityRow, report_filter: str) -> bool:
    if report_filter == FILTER_REPORTED:
        return row.today_checkin is not None
    if report_filter == FILTER_PENDING:
        return row.today_checkin is None
    if report_filter == FILTER_BLOCKERS:
        return row.today_checkin is not None and bool(
            row.today_checkin.blockers.strip()
        )
    if report_filter == FILTER_ATTENTION:
        return row.needs_attention
    return True


def accountability_rows(mentor, *, report_filter: str = FILTER_ALL) -> list:
    """Evaluated learner rows for the mentor's ACTIVE assignments.

    `report_filter` is one of ACCOUNTABILITY_FILTERS; unknown values are
    treated as "all" (the view validates the allow-list first).
    """
    now = timezone.now()
    today = today_local()
    rows = _build_rows(mentor, today, now)
    return [r for r in rows if _matches(r, report_filter)]


def dashboard_summary(mentor) -> dict:
    """Headline counts for the dashboard cards (unfiltered, all mentees)."""
    today = today_local()
    rows = accountability_rows(mentor)
    return {
        "today": today.isoformat(),
        "total_learners": len(rows),
        "reports_submitted_today": sum(
            1 for r in rows if r.today_checkin is not None
        ),
        "reports_pending_today": sum(
            1 for r in rows if r.today_checkin is None
        ),
        "learners_with_blockers": sum(
            1
            for r in rows
            if r.today_checkin is not None and r.today_checkin.blockers.strip()
        ),
        "learners_needing_attention": sum(1 for r in rows if r.needs_attention),
    }
