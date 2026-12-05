"""Event-driven notifications: roadmap approval, pace-partner follow-ups
and task events — plus dedupe on retried operations.
"""

import pytest
from django.contrib.auth import get_user_model

from apps.board.services import column_for_status, create_task, update_task
from apps.board.tests.test_task_review import make_mentor, make_task, make_user
from apps.goals.models import Goal, GoalStatus, Roadmap, RoadmapStatus
from apps.goals.services import approve_roadmap
from apps.goals.tests.test_roadmaps import make_draft_payload
from apps.mentoring.services import assign_mentor, create_followup
from apps.notifications.models import Notification, NotificationType

User = get_user_model()

pytestmark = pytest.mark.django_db


@pytest.fixture
def learner():
    return make_user("learner@ex.com")


@pytest.fixture
def mentor():
    return make_mentor()


@pytest.fixture
def assigned(learner, mentor):
    assign_mentor(user=learner, mentor=mentor)
    return learner, mentor


def types_for(user):
    return set(
        Notification.objects.filter(recipient=user).values_list("type", flat=True)
    )


def make_goal(user):
    return Goal.objects.create(
        user=user,
        title="Learn Django",
        current_level="BEGINNER",
        daily_availability_minutes=45,
        target_duration_days=28,  # matches make_draft_payload() default
        preferred_session_slot="EVENING",
        preferred_language="ENGLISH",
        status=GoalStatus.ACTIVE,
    )


def make_draft(user):
    return Roadmap.objects.create(
        user=user,
        goal=make_goal(user),
        status=RoadmapStatus.DRAFT,
        draft=make_draft_payload(),
    )


@pytest.mark.django_db(transaction=True)
class TestRoadmapApproved:
    def test_approval_notifies_learner(self, learner):
        roadmap = make_draft(learner)
        approve_roadmap(roadmap=roadmap)
        assert NotificationType.ROADMAP_APPROVED in types_for(learner)
        n = Notification.objects.get(recipient=learner)
        assert n.link == "/roadmap"
        assert n.is_read is False

    def test_reapproving_same_roadmap_no_duplicate(self, learner):
        roadmap = make_draft(learner)
        approve_roadmap(roadmap=roadmap)
        approve_roadmap(roadmap=roadmap)  # idempotent early return
        assert (
            Notification.objects.filter(
                recipient=learner, type=NotificationType.ROADMAP_APPROVED
            ).count()
            == 1
        )


@pytest.mark.django_db(transaction=True)
class TestFollowUpNote:
    def test_followup_notifies_assigned_learner(self, assigned):
        learner, mentor = assigned
        create_followup(author=mentor, user=learner, note="Great progress!")
        assert NotificationType.FOLLOWUP_NOTE in types_for(learner)
        n = Notification.objects.get(recipient=learner)
        # The note content stays private — only a generic pointer.
        assert "Great progress" not in n.message

    def test_each_note_notifies_once(self, assigned):
        learner, mentor = assigned
        create_followup(author=mentor, user=learner, note="one")
        create_followup(author=mentor, user=learner, note="two")
        assert (
            Notification.objects.filter(
                recipient=learner, type=NotificationType.FOLLOWUP_NOTE
            ).count()
            == 2
        )


@pytest.mark.django_db(transaction=True)
class TestTaskEvents:
    def _sprint(self, user):
        return make_task(user, status="TODO").sprint

    def test_mentor_created_task_notifies_learner(self, assigned):
        learner, mentor = assigned
        sprint = self._sprint(learner)
        create_task(
            sprint=sprint,
            data={"title": "Extra practice", "day": 2},
            actor=mentor,
        )
        assert NotificationType.TASK_ASSIGNED in types_for(learner)

    def test_learner_created_task_no_notification(self, learner):
        sprint = self._sprint(learner)
        create_task(
            sprint=sprint, data={"title": "Mine", "day": 2}, actor=learner
        )
        assert Notification.objects.count() == 0

    def test_mentor_task_move_to_done_notifies(self, assigned):
        learner, mentor = assigned
        task = make_task(learner, status="IN_PROGRESS", title="Ship it")
        done_col = column_for_status(learner, "DONE")
        update_task(task=task, data={"column": done_col}, actor=mentor)
        assert NotificationType.TASK_DONE in types_for(learner)

    def test_learner_own_move_no_notification(self, learner):
        task = make_task(learner, status="IN_PROGRESS", title="Ship it")
        done_col = column_for_status(learner, "DONE")
        update_task(task=task, data={"column": done_col}, actor=learner)
        assert Notification.objects.count() == 0

    def test_minor_edit_no_notification(self, assigned):
        learner, mentor = assigned
        task = make_task(learner, status="TODO", title="Ship it")
        update_task(task=task, data={"title": "Renamed"}, actor=mentor)
        assert Notification.objects.count() == 0
