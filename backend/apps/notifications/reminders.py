"""Smart reminder eligibility — pure-ish logic, independently testable.

`evaluate_user` decides whether any reminder category is due for one
learner *right now* and creates the resulting in-app notifications.
Everything is gated on the learner's local wall-clock time (their
preferred timezone + selected weekdays + reminder time), so running the
command more often than needed — or at the wrong hour — produces nothing.

Cooldowns are enforced per category on top of per-day dedupe keys, so
repeated runs are idempotent and learners are never nagged.

`evaluate_user_report` returns the same evaluation plus a per-category
outcome ("sent", "deduplicated", "not_due", "disabled", "cooldown", or a
gate reason) so the management command can explain exactly why nothing
was created.
"""

import logging
from datetime import timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.utils import timezone

from apps.checkins.models import CheckIn
from apps.goals.models import RoadmapStatus, RoadmapTask, RoadmapTaskStatus, TaskImportance

from .models import Notification, NotificationType
from .services import REMINDER_CATEGORIES, notify, preferences_for

logger = logging.getLogger(__name__)

# Days without any check-in or task activity before an inactivity nudge.
INACTIVITY_THRESHOLD_DAYS = 3
# Minimum gap between reminders of the same category.
TASK_COOLDOWN_DAYS = 2
INACTIVITY_COOLDOWN_DAYS = 7
# Task reminders focus on high-stakes work; NORMAL/LOW stay quiet.
TASK_REMINDER_IMPORTANCE = (TaskImportance.HIGH, TaskImportance.CRITICAL)

BOARD_LINK = "/board"
DASHBOARD_LINK = "/dashboard"

# Category outcomes reported by evaluate_user_report.
OUTCOME_SENT = "sent"
OUTCOME_DEDUPLICATED = "deduplicated"
OUTCOME_DISABLED = "disabled"
OUTCOME_COOLDOWN = "cooldown"
OUTCOME_ERROR = "error"
OUTCOME_NOT_DUE = "not_due"


def _user_tz(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def _within_cooldown(user, ntype: str, days: int, now) -> bool:
    """True when the learner already got this reminder type recently."""
    return Notification.objects.filter(
        recipient=user,
        type=ntype,
        created_at__gte=now - timedelta(days=days),
    ).exists()


def _outcome(notification: Notification | None, run_started) -> str:
    """Classify a notify() result: fresh row vs dedupe hit."""
    if notification is None:
        return OUTCOME_NOT_DUE
    if notification.created_at >= run_started:
        return OUTCOME_SENT
    return OUTCOME_DEDUPLICATED


def _checkin_due(user, pref, local_now, run_started):
    """Remind only while today's check-in is still pending.

    The check-in endpoint keys reports on the server-local date while the
    reminder gates on the learner's local date — near midnight timezones
    can disagree, so either date counts as submitted.
    """
    today = local_now.date()
    server_today = timezone.localdate()
    submitted = CheckIn.objects.filter(
        user=user, report_date__in={today, server_today}
    ).exists()
    if submitted:
        return None, "checkin already submitted"
    notification = notify(
        recipient=user,
        type=NotificationType.REMINDER_CHECKIN,
        title="Time for your daily check-in",
        message=(
            "A quick check-in keeps your streak alive and helps your "
            "pace partner support you. Two minutes is enough."
        ),
        link=DASHBOARD_LINK,
        dedupe_key=f"reminder:checkin:{user.pk}:{today.isoformat()}",
    )
    return notification, _outcome(notification, run_started)


def _tasks_due(user, pref, local_now, run_started):
    """Nudge about HIGH/CRITICAL tasks whose planned day has arrived.

    `day` is roadmap-relative; elapsed days are measured from when the
    approved roadmap was last written (approval sets updated_at). DONE
    tasks and tasks planned in the future never qualify.
    """
    tasks = (
        RoadmapTask.objects.filter(
            sprint__roadmap__user=user,
            sprint__roadmap__status=RoadmapStatus.APPROVED,
            status__in=[RoadmapTaskStatus.TODO, RoadmapTaskStatus.IN_PROGRESS],
            importance__in=TASK_REMINDER_IMPORTANCE,
        )
        .select_related("sprint__roadmap")
        .only("title", "day", "importance", "sprint__roadmap__updated_at")
    )
    pending = []
    for task in tasks:
        approved_at = task.sprint.roadmap.updated_at
        approved_local = approved_at.astimezone(_user_tz(pref.reminder_timezone)).date()
        elapsed = (local_now.date() - approved_local).days
        # Day 1 of the plan is due on the approval day itself.
        if task.day <= elapsed + 1:
            pending.append(task)
    if not pending:
        return None, "no due high-priority tasks"
    count = len(pending)
    top = ", ".join(t.title for t in pending[:3])
    more = f" and {count - 3} more" if count > 3 else ""
    notification = notify(
        recipient=user,
        type=NotificationType.REMINDER_TASK,
        title=f"{count} high-priority task{'s' if count != 1 else ''} on your board",
        message=(
            f"{top}{more} — planned for now or earlier. "
            "A small step today keeps momentum going."
        ),
        link=BOARD_LINK,
        dedupe_key=f"reminder:task:{user.pk}:{local_now.date().isoformat()}",
    )
    return notification, _outcome(notification, run_started)


def _inactivity_due(user, pref, local_now, run_started):
    """Gentle nudge after a stretch with no check-ins or task activity."""
    last_checkin = (
        CheckIn.objects.filter(user=user)
        .order_by("-report_date")
        .values_list("report_date", flat=True)
        .first()
    )
    last_task_activity = (
        RoadmapTask.objects.filter(sprint__roadmap__user=user)
        .order_by("-updated_at")
        .values_list("updated_at", flat=True)
        .first()
    )
    candidates = []
    if last_checkin is not None:
        candidates.append(last_checkin)
    if last_task_activity is not None:
        candidates.append(
            last_task_activity.astimezone(_user_tz(pref.reminder_timezone)).date()
        )
    if not candidates:
        return None, "no prior activity"  # brand-new learner
    inactive_days = (local_now.date() - max(candidates)).days
    if inactive_days < INACTIVITY_THRESHOLD_DAYS:
        return None, f"active {inactive_days}d ago (< {INACTIVITY_THRESHOLD_DAYS}d)"
    notification = notify(
        recipient=user,
        type=NotificationType.REMINDER_INACTIVITY,
        title="We miss you on the board",
        message=(
            f"It's been {inactive_days} days since your last check-in or "
            "task update. No pressure — even one small step today counts."
        ),
        link=DASHBOARD_LINK,
        dedupe_key=f"reminder:inactivity:{user.pk}:{local_now.date().isoformat()}",
    )
    return notification, _outcome(notification, run_started)


_EVALUATORS = {
    "checkin": _checkin_due,
    "task": _tasks_due,
    "inactivity": _inactivity_due,
}

# Per-category cooldowns (check-in is already once-per-day via dedupe).
_COOLDOWNS = {
    "task": TASK_COOLDOWN_DAYS,
    "inactivity": INACTIVITY_COOLDOWN_DAYS,
}


def evaluate_user_report(user, *, now=None) -> dict:
    """Evaluate `user` and return created notifications + per-category
    outcomes, without raising for per-category failures.

    Report shape::

        {
          "gate": None | "paused" | "weekday_not_selected" | "before_preferred_time",
          "categories": {"checkin": "sent", "task": "cooldown", ...},
          "created": [Notification, ...],
        }
    """
    now = now or timezone.now()
    pref = preferences_for(user)
    report = {"gate": None, "categories": {}, "created": []}

    if pref.paused:
        report["gate"] = "paused"
        return report

    local_tz = _user_tz(pref.reminder_timezone)
    local_now = now.astimezone(local_tz)
    if local_now.weekday() not in (pref.reminder_days or []):
        report["gate"] = "weekday_not_selected"
        return report
    if local_now.time() < pref.reminder_time:
        report["gate"] = "before_preferred_time"
        return report

    for category, (flag, ntype) in REMINDER_CATEGORIES.items():
        if not getattr(pref, flag):
            report["categories"][category] = OUTCOME_DISABLED
            continue
        cooldown = _COOLDOWNS.get(category)
        if cooldown and _within_cooldown(user, ntype, cooldown, now):
            report["categories"][category] = OUTCOME_COOLDOWN
            continue
        try:
            notification, outcome = _EVALUATORS[category](
                user, pref, local_now, now
            )
        except Exception:
            # One bad category must not block the others or the run.
            logger.exception(
                "Reminder evaluation failed: user=%s category=%s", user.pk, category
            )
            report["categories"][category] = OUTCOME_ERROR
            continue
        # `outcome` is an OUTCOME_* constant, or a human reason when the
        # evaluator returned (None, reason) for a not-due case.
        report["categories"][category] = outcome
        # notify() returns the existing row on a dedupe hit — only count
        # rows actually created during this evaluation.
        if notification is not None and notification.created_at >= now:
            report["created"].append(notification)
    return report


def evaluate_user(user, *, now=None) -> list[Notification]:
    """Create any due reminders for `user`; returns the new notifications.

    Safe to call repeatedly: dedupe keys + cooldowns make it idempotent.
    Returns [] when reminders are paused, the weekday isn't selected, the
    preferred local time hasn't arrived, or nothing is due.
    """
    report = evaluate_user_report(user, now=now)
    created = report["created"]
    if created:
        logger.info("Reminders sent: user=%s count=%s", user.pk, len(created))
    return created
