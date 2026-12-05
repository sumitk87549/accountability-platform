"""Smart reminder engine: gating, categories, cooldowns, idempotency.

`evaluate_user` is tested directly with a fixed `now`; the management
command is exercised once end-to-end for the scheduling wrapper.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.utils import timezone

from apps.board.tests.test_task_review import make_task, make_user
from apps.checkins.models import CheckIn
from apps.goals.models import RoadmapTask
from apps.notifications.models import Notification, NotificationType
from apps.notifications.reminders import evaluate_user
from apps.notifications.services import preferences_for

User = get_user_model()

pytestmark = pytest.mark.django_db

IST = ZoneInfo("Asia/Kolkata")
# Monday 2025-01-06, 10:00 IST — a selected weekday, after 09:00 default.
MONDAY_10AM = datetime(2025, 1, 6, 10, 0, tzinfo=IST)
# Sunday — never selected by default.
SUNDAY_10AM = datetime(2025, 1, 5, 10, 0, tzinfo=IST)
# Monday before the preferred time.
MONDAY_7AM = datetime(2025, 1, 6, 7, 0, tzinfo=IST)


@pytest.fixture
def learner():
    return make_user("learner@ex.com")


def types_for(user):
    return set(
        Notification.objects.filter(recipient=user).values_list("type", flat=True)
    )


def submit_checkin_today(user, when=MONDAY_10AM):
    CheckIn.objects.create(
        user=user,
        report_date=when.date(),
        yesterday_accomplishments="x",
        today_plan="y",
    )


class TestGating:
    def test_due_user_gets_checkin_reminder(self, learner):
        created = evaluate_user(learner, now=MONDAY_10AM)
        assert NotificationType.REMINDER_CHECKIN in types_for(learner)
        assert any(n.type == NotificationType.REMINDER_CHECKIN for n in created)

    def test_before_preferred_time_no_reminder(self, learner):
        assert evaluate_user(learner, now=MONDAY_7AM) == []
        assert Notification.objects.count() == 0

    def test_unselected_weekday_no_reminder(self, learner):
        assert evaluate_user(learner, now=SUNDAY_10AM) == []
        assert Notification.objects.count() == 0

    def test_paused_skips_everything(self, learner):
        pref = preferences_for(learner)
        pref.paused = True
        pref.save()
        assert evaluate_user(learner, now=MONDAY_10AM) == []
        assert Notification.objects.count() == 0

    def test_disabled_category_skipped(self, learner):
        pref = preferences_for(learner)
        pref.checkin_enabled = False
        pref.task_enabled = False
        pref.inactivity_enabled = False
        pref.save()
        assert evaluate_user(learner, now=MONDAY_10AM) == []

    def test_custom_weekday_selection(self, learner):
        pref = preferences_for(learner)
        pref.reminder_days = [6]  # Sunday only
        pref.save()
        assert evaluate_user(learner, now=SUNDAY_10AM)
        assert Notification.objects.count() > 0


class TestCheckinReminder:
    def test_submitted_checkin_blocks_reminder(self, learner):
        submit_checkin_today(learner)
        created = evaluate_user(learner, now=MONDAY_10AM)
        assert NotificationType.REMINDER_CHECKIN not in types_for(learner)
        # Other categories may still fire; check-in must not.
        assert all(n.type != NotificationType.REMINDER_CHECKIN for n in created)

    def test_idempotent_same_day(self, learner):
        evaluate_user(learner, now=MONDAY_10AM)
        total = Notification.objects.filter(recipient=learner).count()
        evaluate_user(learner, now=MONDAY_10AM + timedelta(hours=2))
        evaluate_user(learner, now=MONDAY_10AM + timedelta(hours=3))
        assert Notification.objects.filter(recipient=learner).count() == total
        assert (
            Notification.objects.filter(
                recipient=learner, type=NotificationType.REMINDER_CHECKIN
            ).count()
            == 1
        )


class TestTaskReminder:
    def _high_priority_task(self, user, day=1):
        task = make_task(user, status="TODO", title="Critical thing")
        RoadmapTask.objects.filter(pk=task.pk).update(
            importance="CRITICAL", day=day
        )
        # The engine measures plan progress from roadmap.updated_at
        # (set at approval); align it with the fixed test clock.
        from apps.goals.models import Roadmap

        Roadmap.objects.filter(user=user, status="APPROVED").update(
            updated_at=MONDAY_10AM
        )
        return task

    def test_high_priority_due_task_reminds(self, learner):
        self._high_priority_task(learner)
        evaluate_user(learner, now=MONDAY_10AM)
        assert NotificationType.REMINDER_TASK in types_for(learner)

    def test_done_tasks_never_remind(self, learner):
        task = self._high_priority_task(learner)
        task.refresh_from_db()
        done_col = task.column.owner.board_columns.get(is_done=True)
        task.column = done_col
        task.status = "DONE"
        task.save()
        evaluate_user(learner, now=MONDAY_10AM)
        assert NotificationType.REMINDER_TASK not in types_for(learner)

    def test_future_planned_task_not_due(self, learner):
        # day=30 on a roadmap approved "today" -> elapsed 0, not yet due.
        self._high_priority_task(learner, day=30)
        evaluate_user(learner, now=MONDAY_10AM)
        assert NotificationType.REMINDER_TASK not in types_for(learner)

    def test_normal_importance_not_reminded(self, learner):
        make_task(learner, status="TODO", title="Normal thing")
        evaluate_user(learner, now=MONDAY_10AM)
        assert NotificationType.REMINDER_TASK not in types_for(learner)

    def test_task_cooldown(self, learner):
        self._high_priority_task(learner)
        evaluate_user(learner, now=MONDAY_10AM)
        # Next day is still within the 2-day cooldown -> no second nudge.
        tuesday = MONDAY_10AM + timedelta(days=1)
        Notification.objects.filter(
            recipient=learner, type=NotificationType.REMINDER_TASK
        ).update(created_at=timezone.now() - timedelta(days=1))
        evaluate_user(learner, now=tuesday)
        assert (
            Notification.objects.filter(
                recipient=learner, type=NotificationType.REMINDER_TASK
            ).count()
            == 1
        )


class TestInactivityReminder:
    def _go_inactive(self, user, days=10):
        CheckIn.objects.create(
            user=user,
            report_date=MONDAY_10AM.date() - timedelta(days=days),
            yesterday_accomplishments="x",
            today_plan="y",
        )

    def test_inactive_learner_gets_gentle_reminder(self, learner):
        self._go_inactive(learner)
        evaluate_user(learner, now=MONDAY_10AM)
        assert NotificationType.REMINDER_INACTIVITY in types_for(learner)

    def test_recent_activity_blocks_reminder(self, learner):
        submit_checkin_today(learner, when=MONDAY_10AM - timedelta(days=1))
        evaluate_user(learner, now=MONDAY_10AM)
        assert NotificationType.REMINDER_INACTIVITY not in types_for(learner)

    def test_cooldown_blocks_repeat(self, learner):
        self._go_inactive(learner)
        evaluate_user(learner, now=MONDAY_10AM)
        later = MONDAY_10AM + timedelta(days=1)
        evaluate_user(learner, now=later)
        assert (
            Notification.objects.filter(
                recipient=learner, type=NotificationType.REMINDER_INACTIVITY
            ).count()
            == 1
        )

    def test_brand_new_user_not_reminded(self, learner):
        # No check-ins, no tasks -> nothing to be inactive about.
        evaluate_user(learner, now=MONDAY_10AM)
        assert NotificationType.REMINDER_INACTIVITY not in types_for(learner)


class TestIdempotency:
    def test_repeated_runs_create_no_duplicates(self, learner):
        CheckIn.objects.create(
            user=learner,
            report_date=MONDAY_10AM.date() - timedelta(days=10),
            yesterday_accomplishments="x",
            today_plan="y",
        )
        make_task(learner, status="TODO", title="Old task")
        RoadmapTask.objects.update(importance="HIGH", day=1)
        evaluate_user(learner, now=MONDAY_10AM)
        total = Notification.objects.filter(recipient=learner).count()
        for hours in (1, 2, 5):
            evaluate_user(learner, now=MONDAY_10AM + timedelta(hours=hours))
        assert Notification.objects.filter(recipient=learner).count() == total


class TestCommand:
    def test_send_reminders_command(self, learner, capsys):
        call_command("send_reminders")
        out = capsys.readouterr().out
        assert "evaluated=1" in out
        # Second run is a no-op for this user (nothing due at UTC 09:00+ edge
        # aside, dedupe guarantees no duplicate rows either way).
        before = Notification.objects.filter(recipient=learner).count()
        call_command("send_reminders")
        assert Notification.objects.filter(recipient=learner).count() == before
