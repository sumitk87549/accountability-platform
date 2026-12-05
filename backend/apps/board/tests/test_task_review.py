"""Mentor task access under the learner-owned collaborative workflow.

Scrum masters are accountability partners who may collaborate on the
boards of currently assigned learners; completion never requires
approval. Unassigned learners' boards return 404.
"""

import pytest
from django.contrib.auth import get_user_model

from apps.board.models import BoardColumn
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
from apps.mentoring.models import MentorProfile
from apps.mentoring.services import assign_mentor

User = get_user_model()

pytestmark = pytest.mark.django_db

ACTIVE_TASKS = "/api/v1/mentor/active-tasks/"


def make_user(email, role="USER"):
    return User.objects.create_user(email=email, password="x" * 12, role=role)


def make_mentor(email="mentor@ex.com"):
    user = make_user(email, role="SCRUM_MASTER")
    MentorProfile.objects.create(user=user)
    return user


def make_task(user, *, status=RoadmapTaskStatus.IN_PROGRESS, title="Task"):
    goal = Goal.objects.filter(user=user, status=GoalStatus.ACTIVE).first()
    if goal is None:
        goal = Goal.objects.create(
            user=user,
            title="Learn Django",
            current_level="BEGINNER",
            daily_availability_minutes=45,
            preferred_session_slot="EVENING",
            preferred_language="ENGLISH",
            status=GoalStatus.ACTIVE,
        )
    roadmap = Roadmap.objects.filter(user=user, goal=goal, status=RoadmapStatus.APPROVED).first()
    if roadmap is None:
        roadmap = Roadmap.objects.create(
            user=user, goal=goal, status=RoadmapStatus.APPROVED, draft={}
        )
    order = roadmap.sprints.count() + 1
    sprint = Sprint.objects.create(
        roadmap=roadmap, title=f"S{order}", order=order, start_day=1, end_day=7
    )
    return RoadmapTask.objects.create(
        sprint=sprint,
        title=title,
        day=1,
        order=0,
        estimated_minutes=30,
        acceptance_criteria="x",
        status=status,
        column=column_for_status(user, status),
    )


@pytest.fixture
def learner():
    return make_user("learner@ex.com")


@pytest.fixture
def mentor():
    return make_mentor()


@pytest.fixture
def active_task(learner, mentor):
    assign_mentor(user=learner, mentor=mentor)
    return make_task(learner)


class TestRemovedReviewEndpoints:
    def test_approve_endpoint_gone(self, api_client, active_task):
        api_client.force_authenticate(active_task.sprint.roadmap.user)
        res = api_client.post(f"/api/v1/tasks/{active_task.id}/approve/")
        assert res.status_code == 404

    def test_request_changes_endpoint_gone(self, api_client, active_task):
        api_client.force_authenticate(active_task.sprint.roadmap.user)
        res = api_client.post(f"/api/v1/tasks/{active_task.id}/request-changes/")
        assert res.status_code == 404


def done_column_for(user):
    return BoardColumn.objects.get(owner=user, is_done=True)


class TestAssignedMentorCanCollaborate:
    def test_assigned_mentor_can_change_status(self, api_client, mentor, active_task):
        api_client.force_authenticate(mentor)
        res = api_client.patch(
            f"/api/v1/tasks/{active_task.id}/",
            {"column": str(done_column_for(active_task.sprint.roadmap.user).id)},
        )
        assert res.status_code == 200
        active_task.refresh_from_db()
        assert active_task.status == RoadmapTaskStatus.DONE
        assert active_task.last_modified_by == mentor

    def test_assigned_mentor_get_sees_task(self, api_client, mentor, active_task):
        api_client.force_authenticate(mentor)
        res = api_client.get(f"/api/v1/tasks/{active_task.id}/")
        assert res.status_code == 200
        assert res.data["owner_id"] == str(active_task.sprint.roadmap.user_id)

    def test_admin_can_manage_any_board(self, api_client, active_task):
        admin = make_user("admin@ex.com", role="ADMIN")
        api_client.force_authenticate(admin)
        res = api_client.patch(
            f"/api/v1/tasks/{active_task.id}/",
            {"column": str(done_column_for(active_task.sprint.roadmap.user).id)},
        )
        assert res.status_code == 200
        active_task.refresh_from_db()
        assert active_task.status == RoadmapTaskStatus.DONE
        assert active_task.last_modified_by == admin


class TestUnassignedMentorCannotAccess:
    def test_unassigned_mentor_patch_404(self, api_client, active_task):
        other = make_mentor("other@ex.com")
        api_client.force_authenticate(other)
        res = api_client.patch(
            f"/api/v1/tasks/{active_task.id}/",
            {"column": str(done_column_for(active_task.sprint.roadmap.user).id)},
        )
        assert res.status_code == 404
        active_task.refresh_from_db()
        assert active_task.status == RoadmapTaskStatus.IN_PROGRESS

    def test_unassigned_mentor_get_404(self, api_client, active_task):
        other = make_mentor("other@ex.com")
        api_client.force_authenticate(other)
        res = api_client.get(f"/api/v1/tasks/{active_task.id}/")
        assert res.status_code == 404

    def test_ex_mentor_loses_task_access_after_switch(self, api_client, mentor, learner):
        task = make_task(learner)
        assign_mentor(user=learner, mentor=mentor)
        assign_mentor(user=learner, mentor=make_mentor("new@ex.com"))
        api_client.force_authenticate(mentor)
        assert (
            api_client.patch(
                f"/api/v1/tasks/{task.id}/",
                {"column": str(done_column_for(learner).id)},
            ).status_code
            == 404
        )
        assert api_client.get(f"/api/v1/tasks/{task.id}/").status_code == 404


class TestMentorActiveTasks:
    def test_lists_in_progress_for_assigned_mentees_only(self, api_client, mentor, learner):
        mine = make_task(learner, title="Mine")
        make_task(learner, title="Done one", status=RoadmapTaskStatus.DONE)
        make_task(learner, title="Todo one", status=RoadmapTaskStatus.TODO)
        assign_mentor(user=learner, mentor=mentor)

        other_mentee = make_user("other@ex.com")
        make_task(other_mentee, title="Theirs")
        unassigned = make_user("free@ex.com")
        make_task(unassigned, title="Free")

        api_client.force_authenticate(mentor)
        res = api_client.get(ACTIVE_TASKS)
        assert res.status_code == 200
        titles = [t["title"] for t in res.data["results"]]
        assert titles == ["Mine"]
        assert res.data["results"][0]["owner_email"] == "learner@ex.com"
        assert res.data["results"][0]["id"] == str(mine.id)

    def test_ex_mentor_loses_visibility_after_switch(self, api_client, mentor, learner):
        make_task(learner)
        assign_mentor(user=learner, mentor=mentor)
        assign_mentor(user=learner, mentor=make_mentor("new@ex.com"))
        api_client.force_authenticate(mentor)
        res = api_client.get(ACTIVE_TASKS)
        assert res.status_code == 200
        assert res.data["results"] == []

    def test_mentor_without_assignments_sees_empty(self, api_client, mentor):
        make_task(make_user("x@ex.com"))
        api_client.force_authenticate(mentor)
        res = api_client.get(ACTIVE_TASKS)
        assert res.status_code == 200
        assert res.data["results"] == []

    def test_admin_cannot_access(self, api_client):
        admin = make_user("admin@ex.com", role="ADMIN")
        api_client.force_authenticate(admin)
        assert api_client.get(ACTIVE_TASKS).status_code == 403

    def test_user_cannot_access(self, api_client, learner):
        api_client.force_authenticate(learner)
        assert api_client.get(ACTIVE_TASKS).status_code == 403

    def test_anonymous_rejected(self, api_client):
        assert api_client.get(ACTIVE_TASKS).status_code == 401
