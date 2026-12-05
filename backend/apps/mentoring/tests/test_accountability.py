"""Tests for the scrum master accountability dashboard + follow-up notes."""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.board.services import column_for_status
from apps.checkins.models import CheckIn
from apps.goals.models import (
    Goal,
    GoalStatus,
    Roadmap,
    RoadmapStatus,
    RoadmapTask,
    RoadmapTaskStatus,
    Sprint,
)
from apps.mentoring import accountability
from apps.mentoring.models import MentorProfile
from apps.mentoring.services import assign_mentor

User = get_user_model()

pytestmark = pytest.mark.django_db

ASSIGNED = "/api/v1/mentor/assigned-users/"
DASHBOARD = "/api/v1/mentor/dashboard/"
FOLLOWUPS = "/api/v1/admin/followups/"


def make_user(email, role="USER", **kwargs):
    return User.objects.create_user(email=email, password="x" * 12, role=role, **kwargs)


def make_mentor(email="mentor@ex.com"):
    user = make_user(email, role="SCRUM_MASTER")
    MentorProfile.objects.create(user=user)
    return user


def make_goal(user, title="Learn Django"):
    return Goal.objects.create(
        user=user,
        title=title,
        current_level="BEGINNER",
        daily_availability_minutes=45,
        preferred_session_slot="EVENING",
        preferred_language="ENGLISH",
        status=GoalStatus.ACTIVE,
    )


def make_learner(email, mentor=None, with_goal=True):
    user = make_user(email, first_name=email.split("@")[0])
    if with_goal:
        make_goal(user)
    if mentor is not None:
        assign_mentor(user=user, mentor=mentor)
    return user


def make_checkin(user, report_date=None, blockers="", **kwargs):
    return CheckIn.objects.create(
        user=user,
        report_date=report_date or timezone.localdate(),
        yesterday_accomplishments=kwargs.pop("yesterday_accomplishments", "shipped the thing"),
        today_plan=kwargs.pop("today_plan", "keep going"),
        blockers=blockers,
        **kwargs,
    )


def make_task(user, status=RoadmapTaskStatus.TODO, title="Task"):
    goal = Goal.objects.filter(user=user, status=GoalStatus.ACTIVE).first()
    roadmap = Roadmap.objects.filter(user=user, status=RoadmapStatus.APPROVED).first()
    if roadmap is None:
        roadmap = Roadmap.objects.create(
            user=user, goal=goal, status=RoadmapStatus.APPROVED, draft={}
        )
    sprint = Sprint.objects.filter(roadmap=roadmap).first()
    if sprint is None:
        sprint = Sprint.objects.create(roadmap=roadmap, title="S1", order=1, start_day=1, end_day=7)
    order = RoadmapTask.objects.filter(sprint=sprint).count()
    return RoadmapTask.objects.create(
        sprint=sprint,
        title=title,
        day=1,
        order=order,
        estimated_minutes=30,
        status=status,
        column=column_for_status(user, status),
    )


def age_task(task, days):
    RoadmapTask.objects.filter(pk=task.pk).update(updated_at=timezone.now() - timedelta(days=days))
    task.refresh_from_db()


@pytest.fixture
def mentor():
    return make_mentor()


@pytest.fixture
def mentee(mentor):
    return make_learner("mentee@ex.com", mentor=mentor)


class TestDashboardSummary:
    def test_counts_reflect_real_data(self, api_client, mentor):
        submitted = make_learner("a@ex.com", mentor=mentor)
        make_learner("b@ex.com", mentor=mentor)
        blocked = make_learner("c@ex.com", mentor=mentor)
        make_checkin(submitted)
        make_checkin(blocked, blockers="stuck on deploy")
        make_learner("unassigned@ex.com")

        api_client.force_authenticate(mentor)
        res = api_client.get(DASHBOARD)
        assert res.status_code == 200
        data = res.data
        assert data["total_learners"] == 3
        assert data["reports_submitted_today"] == 2
        assert data["reports_pending_today"] == 1
        assert data["learners_with_blockers"] == 1
        # pending + blocked-submitted learners both need attention
        assert data["learners_needing_attention"] == 2
        assert data["today"] == timezone.localdate().isoformat()

    def test_empty_dashboard(self, api_client, mentor):
        api_client.force_authenticate(mentor)
        res = api_client.get(DASHBOARD)
        assert res.status_code == 200
        assert res.data["total_learners"] == 0
        assert res.data["reports_pending_today"] == 0

    def test_user_and_admin_forbidden(self, api_client, mentor, mentee):
        api_client.force_authenticate(mentee)
        assert api_client.get(DASHBOARD).status_code == 403
        api_client.force_authenticate(make_user("admin@ex.com", role="ADMIN"))
        assert api_client.get(DASHBOARD).status_code == 403
        api_client.force_authenticate(None)
        assert api_client.get(DASHBOARD).status_code == 401


class TestAccountabilityRows:
    def test_row_fields(self, api_client, mentor, mentee):
        make_checkin(
            mentee,
            yesterday_accomplishments="did forms",
            today_plan="do tests",
        )
        make_task(mentee, status=RoadmapTaskStatus.TODO)
        make_task(mentee, status=RoadmapTaskStatus.IN_PROGRESS)
        make_task(mentee, status=RoadmapTaskStatus.DONE)
        api_client.force_authenticate(mentor)
        res = api_client.get(ASSIGNED)
        assert res.status_code == 200
        row = res.data["results"][0]
        assert row["id"] == str(mentee.id)
        assert row["goal_title"] == "Learn Django"
        assert row["today_status"] == "submitted"
        assert row["today_checkin"]["yesterday_accomplishments"] == "did forms"
        assert row["today_checkin"]["today_plan"] == "do tests"
        assert row["tasks_todo"] == 1
        assert row["tasks_in_progress"] == 1
        assert row["tasks_done"] == 1
        assert row["in_progress_count"] == 1
        assert row["last_checkin_date"] == timezone.localdate().isoformat()
        assert row["last_activity_at"] is not None

    def test_pending_row_has_null_today_checkin(self, api_client, mentor, mentee):
        api_client.force_authenticate(mentor)
        res = api_client.get(ASSIGNED)
        row = res.data["results"][0]
        assert row["today_status"] == "pending"
        assert row["today_checkin"] is None

    def test_draft_roadmap_tasks_not_counted(self, api_client, mentor, mentee):
        goal = Goal.objects.get(user=mentee)
        Roadmap.objects.create(user=mentee, goal=goal, status=RoadmapStatus.DRAFT, draft={})
        api_client.force_authenticate(mentor)
        res = api_client.get(ASSIGNED)
        row = res.data["results"][0]
        assert row["tasks_todo"] == 0

    def test_scoped_to_active_assignment(self, api_client, mentor, mentee):
        other = make_learner("other@ex.com", mentor=make_mentor("m2@ex.com"))
        make_checkin(other)
        api_client.force_authenticate(mentor)
        res = api_client.get(ASSIGNED)
        ids = [r["id"] for r in res.data["results"]]
        assert ids == [str(mentee.id)]


class TestFilters:
    @pytest.fixture
    def learners(self, mentor):
        reported = make_learner("reported@ex.com", mentor=mentor)
        make_checkin(reported)
        blocked = make_learner("blocked@ex.com", mentor=mentor)
        make_checkin(blocked, blockers="need help")
        pending = make_learner("pending@ex.com", mentor=mentor)
        make_checkin(pending, report_date=timezone.localdate() - timedelta(days=1))
        return reported, blocked, pending

    def emails(self, res):
        return sorted(r["email"] for r in res.data["results"])

    def test_filter_reported(self, api_client, mentor, learners):
        api_client.force_authenticate(mentor)
        res = api_client.get(f"{ASSIGNED}?filter=reported")
        assert self.emails(res) == ["blocked@ex.com", "reported@ex.com"]

    def test_filter_pending(self, api_client, mentor, learners):
        api_client.force_authenticate(mentor)
        res = api_client.get(f"{ASSIGNED}?filter=pending")
        assert self.emails(res) == ["pending@ex.com"]

    def test_filter_blockers(self, api_client, mentor, learners):
        api_client.force_authenticate(mentor)
        res = api_client.get(f"{ASSIGNED}?filter=blockers")
        assert self.emails(res) == ["blocked@ex.com"]

    def test_filter_attention(self, api_client, mentor, learners):
        api_client.force_authenticate(mentor)
        res = api_client.get(f"{ASSIGNED}?filter=attention")
        # pending missed today; blocked + reported have no other issues but
        # blocked reported blockers today. reported has recent checkin so
        # only missed_today does not apply — wait: reported DID submit today.
        assert set(self.emails(res)) == {
            "blocked@ex.com",
            "pending@ex.com",
        }

    def test_invalid_filter_400(self, api_client, mentor):
        api_client.force_authenticate(mentor)
        res = api_client.get(f"{ASSIGNED}?filter=bogus")
        assert res.status_code == 400
        assert res.data["code"] == "invalid_filter"


class TestAttentionRules:
    def test_missed_today_report(self, api_client, mentor, mentee):
        # fresh learner, no check-ins at all
        api_client.force_authenticate(mentor)
        res = api_client.get(ASSIGNED)
        row = res.data["results"][0]
        assert row["needs_attention"] is True
        assert accountability.REASON_MISSED_TODAY in row["attention_reasons"]
        assert accountability.REASON_NO_RECENT_CHECKIN in row["attention_reasons"]

    def test_reported_blockers_reason(self, api_client, mentor, mentee):
        make_checkin(mentee, blockers="  stuck  ")
        api_client.force_authenticate(mentor)
        res = api_client.get(ASSIGNED)
        row = res.data["results"][0]
        assert accountability.REASON_BLOCKERS in row["attention_reasons"]
        # submitted today + fresh checkin -> no missed/no-recent reasons
        assert accountability.REASON_MISSED_TODAY not in row["attention_reasons"]
        assert accountability.REASON_NO_RECENT_CHECKIN not in row["attention_reasons"]

    def test_no_recent_checkin_reason(self, api_client, mentor, mentee):
        old = timezone.localdate() - timedelta(days=accountability.RECENT_CHECKIN_STALE_DAYS + 1)
        make_checkin(mentee, report_date=old)
        api_client.force_authenticate(mentor)
        res = api_client.get(ASSIGNED)
        row = res.data["results"][0]
        assert accountability.REASON_NO_RECENT_CHECKIN in row["attention_reasons"]
        assert row["last_checkin_date"] == old.isoformat()

    def test_stale_task_progress_reason(self, api_client, mentor, mentee):
        make_checkin(mentee)  # fresh report, no checkin reasons
        task = make_task(mentee, status=RoadmapTaskStatus.IN_PROGRESS)
        age_task(task, accountability.STALE_TASK_PROGRESS_DAYS + 1)
        api_client.force_authenticate(mentor)
        res = api_client.get(ASSIGNED)
        row = res.data["results"][0]
        assert accountability.REASON_STALE_TASKS in row["attention_reasons"]
        assert row["needs_attention"] is True

    def test_recent_task_progress_not_flagged(self, api_client, mentor, mentee):
        make_checkin(mentee)
        make_task(mentee, status=RoadmapTaskStatus.IN_PROGRESS)
        api_client.force_authenticate(mentor)
        res = api_client.get(ASSIGNED)
        row = res.data["results"][0]
        assert accountability.REASON_STALE_TASKS not in row["attention_reasons"]
        assert row["needs_attention"] is False

    def test_stale_tasks_ignored_without_open_tasks(self, api_client, mentor, mentee):
        make_checkin(mentee)
        task = make_task(mentee, status=RoadmapTaskStatus.DONE)
        age_task(task, accountability.STALE_TASK_PROGRESS_DAYS + 1)
        api_client.force_authenticate(mentor)
        res = api_client.get(ASSIGNED)
        row = res.data["results"][0]
        assert accountability.REASON_STALE_TASKS not in row["attention_reasons"]

    def test_local_date_boundary(self, api_client, mentor, mentee):
        """'Today' follows the configured Django timezone, not UTC-naive math."""
        yesterday = timezone.localdate() - timedelta(days=1)
        make_checkin(mentee, report_date=yesterday)
        api_client.force_authenticate(mentor)
        res = api_client.get(ASSIGNED)
        row = res.data["results"][0]
        assert row["today_status"] == "pending"
        assert row["last_checkin_date"] == yesterday.isoformat()
        # yesterday is within the stale window -> no no_recent_checkin
        assert accountability.REASON_NO_RECENT_CHECKIN not in row["attention_reasons"]


class TestFollowUps:
    def url(self, user_id):
        return f"/api/v1/mentor/users/{user_id}/followups/"

    def test_create_and_list_own_notes(self, api_client, mentor, mentee):
        api_client.force_authenticate(mentor)
        res = api_client.post(
            self.url(mentee.id), {"note": "Check in about the blocker"}, format="json"
        )
        assert res.status_code == 201
        assert res.data["author"] == mentor.id
        assert res.data["user"] == mentee.id
        assert res.data["author_email"] == mentor.email

        res = api_client.get(self.url(mentee.id))
        assert res.status_code == 200
        assert len(res.data["results"]) == 1
        assert res.data["results"][0]["note"] == "Check in about the blocker"

    def test_blank_note_rejected(self, api_client, mentor, mentee):
        api_client.force_authenticate(mentor)
        res = api_client.post(self.url(mentee.id), {"note": "   "}, format="json")
        assert res.status_code == 400

    def test_unassigned_learner_404(self, api_client, mentor):
        stranger = make_user("stranger@ex.com")
        api_client.force_authenticate(mentor)
        assert api_client.get(self.url(stranger.id)).status_code == 404
        assert (
            api_client.post(self.url(stranger.id), {"note": "hi"}, format="json").status_code == 404
        )

    def test_notes_are_private_per_mentor(self, api_client, mentor, mentee):
        mentor2 = make_mentor("mentor2@ex.com")
        api_client.force_authenticate(mentor)
        api_client.post(self.url(mentee.id), {"note": "mentor1 private"}, format="json")

        # Reassign to mentor2: mentor1 loses all access to the learner.
        assign_mentor(user=mentee, mentor=mentor2)
        assert api_client.get(self.url(mentee.id)).status_code == 404
        assert (
            api_client.post(self.url(mentee.id), {"note": "late note"}, format="json").status_code
            == 404
        )

        # mentor2 sees only their OWN notes — mentor1's note stays hidden.
        api_client.force_authenticate(mentor2)
        api_client.post(self.url(mentee.id), {"note": "mentor2 note"}, format="json")
        res = api_client.get(self.url(mentee.id))
        notes = [n["note"] for n in res.data["results"]]
        assert notes == ["mentor2 note"]

    def test_learner_cannot_access_followups(self, api_client, mentor, mentee):
        api_client.force_authenticate(mentor)
        api_client.post(self.url(mentee.id), {"note": "private"}, format="json")
        api_client.force_authenticate(mentee)
        assert api_client.get(self.url(mentee.id)).status_code == 403
        assert api_client.post(self.url(mentee.id), {"note": "x"}, format="json").status_code == 403

    def test_admin_sees_all_notes(self, api_client, mentor, mentee):
        api_client.force_authenticate(mentor)
        api_client.post(self.url(mentee.id), {"note": "m1 note"}, format="json")
        admin = make_user("admin@ex.com", role="ADMIN")
        api_client.force_authenticate(admin)
        res = api_client.get(f"{FOLLOWUPS}?user={mentee.id}")
        assert res.status_code == 200
        notes = [n["note"] for n in res.data["results"]]
        assert notes == ["m1 note"]

        # admin cannot use the mentor endpoint
        assert api_client.get(self.url(mentee.id)).status_code == 403

    def test_mentor_cannot_use_admin_route(self, api_client, mentor):
        api_client.force_authenticate(mentor)
        assert api_client.get(FOLLOWUPS).status_code == 403
