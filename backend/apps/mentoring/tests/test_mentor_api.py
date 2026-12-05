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
from apps.mentoring.models import MentorProfile
from apps.mentoring.services import assign_mentor

User = get_user_model()

pytestmark = pytest.mark.django_db

ASSIGNED = "/api/v1/mentor/assigned-users/"
ACTIVE_TASKS = "/api/v1/mentor/active-tasks/"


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


def make_active_task(user, title="In progress"):
    goal = Goal.objects.filter(user=user, status=GoalStatus.ACTIVE).first()
    if goal is None:
        goal = make_goal(user)
    roadmap = Roadmap.objects.create(user=user, goal=goal, status=RoadmapStatus.APPROVED, draft={})
    sprint = Sprint.objects.create(roadmap=roadmap, title="S1", order=1, start_day=1, end_day=7)
    return RoadmapTask.objects.create(
        sprint=sprint,
        title=title,
        day=1,
        order=0,
        estimated_minutes=30,
        acceptance_criteria="x",
        status=RoadmapTaskStatus.IN_PROGRESS,
        column=column_for_status(user, RoadmapTaskStatus.IN_PROGRESS),
    )


@pytest.fixture
def mentor():
    return make_mentor()


@pytest.fixture
def mentee(mentor):
    user = make_user("mentee@ex.com", first_name="Mia")
    make_goal(user)
    assign_mentor(user=user, mentor=mentor)
    return user


class TestAssignedUsers:
    def test_lists_only_assigned_users(self, api_client, mentor):
        assign_mentor(user=make_user("a@ex.com"), mentor=mentor)
        assign_mentor(user=make_user("b@ex.com"), mentor=make_mentor("m2@ex.com"))
        make_user("unassigned@ex.com")
        api_client.force_authenticate(mentor)
        res = api_client.get(ASSIGNED)
        assert res.status_code == 200
        emails = [u["email"] for u in res.data["results"]]
        assert emails == ["a@ex.com"]

    def test_summary_includes_goal_and_activity(self, api_client, mentor, mentee):
        CheckIn.objects.create(
            user=mentee,
            report_date=timezone.localdate(),
            yesterday_accomplishments="y",
            today_plan="t",
        )
        make_active_task(mentee)
        api_client.force_authenticate(mentor)
        res = api_client.get(ASSIGNED)
        row = res.data["results"][0]
        assert row["email"] == "mentee@ex.com"
        assert row["goal_title"] == "Learn Django"
        assert row["in_progress_count"] == 1
        assert row["last_checkin_date"] is not None

    def test_empty_when_nobody_assigned(self, api_client, mentor):
        api_client.force_authenticate(mentor)
        res = api_client.get(ASSIGNED)
        assert res.status_code == 200
        assert res.data["results"] == []

    def test_user_cannot_access(self, api_client, mentee):
        api_client.force_authenticate(mentee)
        assert api_client.get(ASSIGNED).status_code == 403

    def test_admin_cannot_access_mentor_endpoint(self, api_client):
        admin = make_user("admin@ex.com", role="ADMIN")
        api_client.force_authenticate(admin)
        assert api_client.get(ASSIGNED).status_code == 403

    def test_anonymous_rejected(self, api_client):
        assert api_client.get(ASSIGNED).status_code == 401


class TestAssignedUserDetail:
    def test_detail_for_assigned_user(self, api_client, mentor, mentee):
        CheckIn.objects.create(
            user=mentee,
            report_date=timezone.localdate(),
            yesterday_accomplishments="yesterday wins",
            today_plan="today plan",
        )
        task = make_active_task(mentee)
        api_client.force_authenticate(mentor)
        res = api_client.get(f"/api/v1/mentor/users/{mentee.id}/")
        assert res.status_code == 200
        data = res.data
        assert data["user"]["email"] == "mentee@ex.com"
        assert data["goal"]["title"] == "Learn Django"
        assert data["roadmap"]["status"] == "APPROVED"
        assert len(data["recent_checkins"]) == 1
        assert data["recent_checkins"][0]["today_plan"] == "today plan"
        assert [t["id"] for t in data["active_tasks"]] == [str(task.id)]

    def test_unassigned_user_404(self, api_client, mentor):
        stranger = make_user("stranger@ex.com")
        api_client.force_authenticate(mentor)
        res = api_client.get(f"/api/v1/mentor/users/{stranger.id}/")
        assert res.status_code == 404

    def test_other_mentors_user_404(self, api_client, mentor):
        other_mentee = make_user("other@ex.com")
        assign_mentor(user=other_mentee, mentor=make_mentor("m2@ex.com"))
        api_client.force_authenticate(mentor)
        res = api_client.get(f"/api/v1/mentor/users/{other_mentee.id}/")
        assert res.status_code == 404

    def test_ex_mentor_loses_detail_access(self, api_client, mentor, mentee):
        assign_mentor(user=mentee, mentor=make_mentor("m2@ex.com"))
        api_client.force_authenticate(mentor)
        res = api_client.get(f"/api/v1/mentor/users/{mentee.id}/")
        assert res.status_code == 404


class TestActiveTasks:
    def test_lists_active_tasks_for_mentees_only(self, api_client, mentor):
        mine = make_user("mine@ex.com")
        theirs = make_user("theirs@ex.com")
        unassigned = make_user("free@ex.com")
        assign_mentor(user=mine, mentor=mentor)
        assign_mentor(user=theirs, mentor=make_mentor("m2@ex.com"))
        t1 = make_active_task(mine, "Mine")
        make_active_task(theirs, "Theirs")
        make_active_task(unassigned, "Free")
        api_client.force_authenticate(mentor)
        res = api_client.get(ACTIVE_TASKS)
        assert res.status_code == 200
        titles = [t["title"] for t in res.data["results"]]
        assert titles == ["Mine"]
        assert res.data["results"][0]["owner_email"] == "mine@ex.com"
        assert res.data["results"][0]["id"] == str(t1.id)

    def test_mentor_without_assignments_sees_empty(self, api_client, mentor):
        make_active_task(make_user("x@ex.com"))
        api_client.force_authenticate(mentor)
        res = api_client.get(ACTIVE_TASKS)
        assert res.status_code == 200
        assert res.data["results"] == []
