import pytest
from django.contrib.auth import get_user_model

from apps.board.services import column_for_status
from apps.goals.models import (
    Goal,
    GoalStatus,
    Roadmap,
    RoadmapStatus,
    RoadmapTask,
    RoadmapTaskStatus,
    Sprint,
)
from apps.mentoring.models import MentorAssignment, MentorProfile

User = get_user_model()

pytestmark = pytest.mark.django_db

USERS = "/api/v1/admin/users/"
MENTORS = "/api/v1/admin/mentors/"
ASSIGNMENTS = "/api/v1/admin/assignments/"


def make_user(email, role="USER", **kwargs):
    return User.objects.create_user(email=email, password="x" * 12, role=role, **kwargs)


def make_mentor(email="mentor@ex.com"):
    user = make_user(email, role="SCRUM_MASTER")
    MentorProfile.objects.create(user=user)
    return user


@pytest.fixture
def admin():
    return make_user("admin@ex.com", role="ADMIN")


@pytest.fixture
def learner():
    return make_user("learner@ex.com")


@pytest.fixture
def mentor():
    return make_mentor()


class TestAdminUserList:
    def test_admin_lists_all_users(self, api_client, admin, learner, mentor):
        api_client.force_authenticate(admin)
        res = api_client.get(USERS)
        assert res.status_code == 200
        emails = {u["email"] for u in res.data["results"]}
        assert {"admin@ex.com", "learner@ex.com", "mentor@ex.com"} <= emails

    def test_filter_by_role(self, api_client, admin, learner, mentor):
        api_client.force_authenticate(admin)
        res = api_client.get(f"{USERS}?role=SCRUM_MASTER")
        assert res.status_code == 200
        assert [u["email"] for u in res.data["results"]] == ["mentor@ex.com"]

    def test_shows_current_mentor(self, api_client, admin, learner, mentor):
        MentorAssignment.objects.create(user=learner, mentor=mentor)
        api_client.force_authenticate(admin)
        res = api_client.get(USERS)
        row = next(u for u in res.data["results"] if u["email"] == "learner@ex.com")
        assert row["current_mentor_email"] == "mentor@ex.com"
        assert row["current_mentor_id"] == str(mentor.id)

    def test_user_cannot_access(self, api_client, learner):
        api_client.force_authenticate(learner)
        assert api_client.get(USERS).status_code == 403

    def test_scrum_master_cannot_access(self, api_client, mentor):
        api_client.force_authenticate(mentor)
        assert api_client.get(USERS).status_code == 403

    def test_anonymous_rejected(self, api_client):
        assert api_client.get(USERS).status_code == 401


class TestAdminUserDetail:
    def test_detail_includes_goal_roadmap_and_history(self, api_client, admin, learner, mentor):
        goal = Goal.objects.create(
            user=learner,
            title="Learn Django",
            current_level="BEGINNER",
            daily_availability_minutes=45,
            preferred_session_slot="EVENING",
            preferred_language="ENGLISH",
            status=GoalStatus.ACTIVE,
        )
        roadmap = Roadmap.objects.create(
            user=learner, goal=goal, status=RoadmapStatus.APPROVED, draft={}
        )
        sprint = Sprint.objects.create(roadmap=roadmap, title="S1", order=1, start_day=1, end_day=7)
        RoadmapTask.objects.create(
            sprint=sprint,
            title="T1",
            day=1,
            order=0,
            estimated_minutes=30,
            acceptance_criteria="x",
            status=RoadmapTaskStatus.DONE,
            column=column_for_status(learner, RoadmapTaskStatus.DONE),
        )
        MentorAssignment.objects.create(user=learner, mentor=mentor)

        api_client.force_authenticate(admin)
        res = api_client.get(f"{USERS}{learner.id}/")
        assert res.status_code == 200
        data = res.data
        assert data["user"]["email"] == "learner@ex.com"
        assert data["goal"]["title"] == "Learn Django"
        assert data["roadmap"]["total_tasks"] == 1
        assert data["roadmap"]["done_tasks"] == 1
        assert data["active_assignment"]["mentor_email"] == "mentor@ex.com"
        assert len(data["assignments"]) == 1

    def test_detail_404_for_unknown_user(self, api_client, admin):
        import uuid

        api_client.force_authenticate(admin)
        res = api_client.get(f"{USERS}{uuid.uuid4()}/")
        assert res.status_code == 404

    def test_detail_requires_admin(self, api_client, learner):
        api_client.force_authenticate(learner)
        assert api_client.get(f"{USERS}{learner.id}/").status_code == 403


class TestAdminUserCheckins:
    def test_admin_reads_user_checkin_history(self, api_client, admin, learner):
        from apps.checkins.models import CheckIn

        CheckIn.objects.create(
            user=learner,
            report_date="2026-12-01",
            yesterday_accomplishments="y",
            today_plan="t",
        )
        api_client.force_authenticate(admin)
        res = api_client.get(f"{USERS}{learner.id}/checkins/")
        assert res.status_code == 200
        assert len(res.data["results"]) == 1
        assert res.data["results"][0]["user_email"] == "learner@ex.com"

    def test_user_cannot_access(self, api_client, learner):
        api_client.force_authenticate(learner)
        assert api_client.get(f"{USERS}{learner.id}/checkins/").status_code == 403


class TestAdminMentors:
    def test_admin_lists_mentors_with_counts(self, api_client, admin, mentor, learner):
        MentorAssignment.objects.create(user=learner, mentor=mentor)
        api_client.force_authenticate(admin)
        res = api_client.get(MENTORS)
        assert res.status_code == 200
        row = res.data["results"][0]
        assert row["email"] == "mentor@ex.com"
        assert row["assigned_count"] == 1

    def test_non_admin_cannot_list(self, api_client, learner):
        api_client.force_authenticate(learner)
        assert api_client.get(MENTORS).status_code == 403

    def test_admin_creates_mentor(self, api_client, admin):
        api_client.force_authenticate(admin)
        res = api_client.post(
            MENTORS,
            {"email": "newmentor@ex.com", "first_name": "New"},
            format="json",
        )
        assert res.status_code == 201
        data = res.data
        assert data["email"] == "newmentor@ex.com"
        assert data["role"] == "SCRUM_MASTER"
        assert data["temporary_password"]
        user = User.objects.get(email="newmentor@ex.com")
        assert user.role == "SCRUM_MASTER"
        assert MentorProfile.objects.filter(user=user).exists()
        # Password is hashed, never stored plaintext.
        assert user.password != data["temporary_password"]
        assert user.check_password(data["temporary_password"])

    def test_create_mentor_duplicate_email_rejected(self, api_client, admin, mentor):
        api_client.force_authenticate(admin)
        res = api_client.post(MENTORS, {"email": "mentor@ex.com"}, format="json")
        assert res.status_code == 400

    def test_user_cannot_create_mentor(self, api_client, learner):
        api_client.force_authenticate(learner)
        res = api_client.post(MENTORS, {"email": "sneaky@ex.com"}, format="json")
        assert res.status_code == 403
        assert not User.objects.filter(email="sneaky@ex.com").exists()

    def test_public_signup_cannot_pick_scrum_master_role(self, api_client):
        res = api_client.post(
            "/api/v1/auth/signup/",
            {
                "email": "pretender@ex.com",
                "password": "supersecret1",
                "password_confirm": "supersecret1",
                "role": "SCRUM_MASTER",
            },
            format="json",
        )
        assert res.status_code == 201
        assert res.data["role"] == "USER"
        assert not MentorProfile.objects.filter(user__email="pretender@ex.com").exists()


class TestAdminAssignments:
    def test_admin_assigns_mentor(self, api_client, admin, learner, mentor):
        api_client.force_authenticate(admin)
        res = api_client.post(
            f"{ASSIGNMENTS}create/",
            {"user": str(learner.id), "mentor": str(mentor.id), "reason": "onboarding"},
            format="json",
        )
        assert res.status_code == 201
        assert res.data["is_active"] is True
        assert res.data["mentor_email"] == "mentor@ex.com"
        assert MentorAssignment.objects.filter(user=learner, ended_at__isnull=True).exists()

    def test_admin_reassigns_and_preserves_history(self, api_client, admin, learner, mentor):
        other = make_mentor("mentor2@ex.com")
        api_client.force_authenticate(admin)
        api_client.post(
            f"{ASSIGNMENTS}create/",
            {"user": str(learner.id), "mentor": str(mentor.id)},
            format="json",
        )
        res = api_client.post(
            f"{ASSIGNMENTS}create/",
            {"user": str(learner.id), "mentor": str(other.id)},
            format="json",
        )
        assert res.status_code == 201
        assert MentorAssignment.objects.filter(user=learner).count() == 2
        active = MentorAssignment.objects.get(user=learner, ended_at__isnull=True)
        assert active.mentor == other

    def test_assign_rejects_non_mentor(self, api_client, admin, learner):
        other_user = make_user("plain@ex.com")
        api_client.force_authenticate(admin)
        res = api_client.post(
            f"{ASSIGNMENTS}create/",
            {"user": str(learner.id), "mentor": str(other_user.id)},
            format="json",
        )
        assert res.status_code == 400
        assert res.data["code"] == "invalid_assignment"

    def test_assign_rejects_admin_as_mentor(self, api_client, admin, learner):
        api_client.force_authenticate(admin)
        res = api_client.post(
            f"{ASSIGNMENTS}create/",
            {"user": str(learner.id), "mentor": str(admin.id)},
            format="json",
        )
        assert res.status_code == 400

    def test_assign_rejects_non_user_target(self, api_client, admin, mentor):
        api_client.force_authenticate(admin)
        res = api_client.post(
            f"{ASSIGNMENTS}create/",
            {"user": str(mentor.id), "mentor": str(mentor.id)},
            format="json",
        )
        assert res.status_code == 400

    def test_assign_unknown_ids_404(self, api_client, admin, learner):
        import uuid

        api_client.force_authenticate(admin)
        res = api_client.post(
            f"{ASSIGNMENTS}create/",
            {"user": str(learner.id), "mentor": str(uuid.uuid4())},
            format="json",
        )
        assert res.status_code == 404

    def test_non_admin_cannot_assign(self, api_client, learner, mentor):
        api_client.force_authenticate(learner)
        res = api_client.post(
            f"{ASSIGNMENTS}create/",
            {"user": str(learner.id), "mentor": str(mentor.id)},
            format="json",
        )
        assert res.status_code == 403
        assert not MentorAssignment.objects.exists()

    def test_scrum_master_cannot_assign_even_to_self(self, api_client, mentor, learner):
        api_client.force_authenticate(mentor)
        res = api_client.post(
            f"{ASSIGNMENTS}create/",
            {"user": str(learner.id), "mentor": str(mentor.id)},
            format="json",
        )
        assert res.status_code == 403

    def test_end_assignment(self, api_client, admin, learner, mentor):
        MentorAssignment.objects.create(user=learner, mentor=mentor)
        api_client.force_authenticate(admin)
        res = api_client.post(f"{ASSIGNMENTS}end/", {"user": str(learner.id)}, format="json")
        assert res.status_code == 200
        assert res.data["ended"] is True
        assert not MentorAssignment.objects.filter(user=learner, ended_at__isnull=True).exists()

    def test_assignment_history_endpoint(self, api_client, admin, learner, mentor):
        MentorAssignment.objects.create(user=learner, mentor=mentor)
        api_client.force_authenticate(admin)
        res = api_client.get(f"{ASSIGNMENTS}?user={learner.id}")
        assert res.status_code == 200
        assert len(res.data["results"]) == 1
        assert res.data["results"][0]["user_email"] == "learner@ex.com"
