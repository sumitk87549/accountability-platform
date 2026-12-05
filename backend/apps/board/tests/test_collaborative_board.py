"""Collaborative task board: learner + assigned scrum master + admin.

Covers board listing via ?user=, task creation, edits, status
transitions, audit fields and ownership preservation.
"""

import pytest
from django.contrib.auth import get_user_model

from apps.board.models import BoardColumn
from apps.goals.models import RoadmapTaskStatus, Sprint
from apps.mentoring.services import assign_mentor

from .test_task_review import make_mentor, make_task, make_user

User = get_user_model()

pytestmark = pytest.mark.django_db

TASKS = "/api/v1/tasks/"


@pytest.fixture
def learner():
    return make_user("learner@ex.com")


@pytest.fixture
def mentor():
    return make_mentor()


@pytest.fixture
def assigned(learner, mentor):
    assign_mentor(user=learner, mentor=mentor)
    return learner


def sprint_id_of(task):
    return str(task.sprint_id)


class TestBoardListing:
    def test_learner_lists_own_board(self, api_client, learner):
        task = make_task(learner)
        api_client.force_authenticate(learner)
        res = api_client.get(TASKS)
        assert res.status_code == 200
        ids = [t["id"] for t in res.data["results"]]
        assert str(task.id) in ids

    def test_mentor_lists_assigned_learner_board(self, api_client, mentor, assigned):
        task = make_task(assigned)
        api_client.force_authenticate(mentor)
        res = api_client.get(TASKS, {"user": str(assigned.id)})
        assert res.status_code == 200
        assert str(task.id) in [t["id"] for t in res.data["results"]]

    def test_mentor_cannot_list_unassigned_board(self, api_client, mentor, learner):
        make_task(learner)
        api_client.force_authenticate(mentor)
        res = api_client.get(TASKS, {"user": str(learner.id)})
        assert res.status_code == 404

    def test_ex_mentor_cannot_list_after_switch(self, api_client, mentor, learner):
        make_task(learner)
        assign_mentor(user=learner, mentor=mentor)
        assign_mentor(user=learner, mentor=make_mentor("new@ex.com"))
        api_client.force_authenticate(mentor)
        res = api_client.get(TASKS, {"user": str(learner.id)})
        assert res.status_code == 404

    def test_admin_lists_any_board(self, api_client, learner):
        task = make_task(learner)
        admin = make_user("admin@ex.com", role="ADMIN")
        api_client.force_authenticate(admin)
        res = api_client.get(TASKS, {"user": str(learner.id)})
        assert res.status_code == 200
        assert str(task.id) in [t["id"] for t in res.data["results"]]

    def test_user_cannot_list_other_board(self, api_client, learner):
        other = make_user("other@ex.com")
        api_client.force_authenticate(other)
        res = api_client.get(TASKS, {"user": str(learner.id)})
        assert res.status_code == 404

    def test_board_response_includes_audit_fields(self, api_client, mentor, assigned):
        task = make_task(assigned, status=RoadmapTaskStatus.TODO)
        api_client.force_authenticate(mentor)
        api_client.patch(f"{TASKS}{task.id}/", {"title": "Mentor edit"})
        api_client.force_authenticate(assigned)
        res = api_client.get(TASKS)
        row = next(t for t in res.data["results"] if t["id"] == str(task.id))
        assert row["owner_id"] == str(assigned.id)
        assert row["last_modified_by"] == str(mentor.id)
        assert row["last_modified_by_email"] == "mentor@ex.com"


class TestTaskCreation:
    def payload(self, task, **overrides):
        data = {
            "sprint": sprint_id_of(task),
            "title": "Practice scales",
            "day": 2,
            "estimated_minutes": 30,
        }
        data.update(overrides)
        return data

    def test_learner_creates_task(self, api_client, learner):
        existing = make_task(learner)
        api_client.force_authenticate(learner)
        res = api_client.post(TASKS, self.payload(existing))
        assert res.status_code == 201
        assert res.data["status"] == "TODO"
        assert res.data["owner_id"] == str(learner.id)
        assert res.data["last_modified_by"] == str(learner.id)
        assert res.data["order"] == existing.order + 1

    def test_assigned_mentor_creates_task_for_learner(self, api_client, mentor, assigned):
        existing = make_task(assigned)
        api_client.force_authenticate(mentor)
        res = api_client.post(TASKS, self.payload(existing))
        assert res.status_code == 201
        task = res.data
        assert task["owner_id"] == str(assigned.id)
        assert task["last_modified_by"] == str(mentor.id)

    def test_admin_creates_task_for_any_learner(self, api_client, learner):
        existing = make_task(learner)
        admin = make_user("admin@ex.com", role="ADMIN")
        api_client.force_authenticate(admin)
        res = api_client.post(TASKS, self.payload(existing))
        assert res.status_code == 201
        assert res.data["owner_id"] == str(learner.id)

    def test_unassigned_mentor_cannot_create(self, api_client, mentor, learner):
        existing = make_task(learner)
        api_client.force_authenticate(mentor)
        res = api_client.post(TASKS, self.payload(existing))
        assert res.status_code == 404

    def test_create_uses_goal_task_defaults(self, api_client, learner):
        existing = make_task(learner)
        goal = existing.sprint.roadmap.goal
        goal.default_task_minutes = 45
        goal.default_task_difficulty = "HARD"
        goal.save()
        api_client.force_authenticate(learner)
        res = api_client.post(
            TASKS,
            {
                "sprint": sprint_id_of(existing),
                "title": "Defaults apply",
                "day": 2,
            },
        )
        assert res.status_code == 201
        assert res.data["estimated_minutes"] == 45
        assert res.data["difficulty"] == "HARD"
        assert res.data["importance"] == "NORMAL"

    def test_create_explicit_attributes(self, api_client, learner):
        existing = make_task(learner)
        api_client.force_authenticate(learner)
        res = api_client.post(
            TASKS,
            self.payload(
                existing,
                importance="CRITICAL",
                difficulty="EASY",
                estimated_minutes=15,
            ),
        )
        assert res.status_code == 201
        assert res.data["importance"] == "CRITICAL"
        assert res.data["difficulty"] == "EASY"
        assert res.data["estimated_minutes"] == 15

    def test_create_rejects_invalid_importance(self, api_client, learner):
        existing = make_task(learner)
        api_client.force_authenticate(learner)
        res = api_client.post(TASKS, self.payload(existing, importance="URGENT"))
        assert res.status_code == 400

    def test_create_with_explicit_column(self, api_client, learner):
        existing = make_task(learner)
        done = BoardColumn.objects.get(owner=learner, is_done=True)
        api_client.force_authenticate(learner)
        res = api_client.post(
            TASKS,
            self.payload(existing, column=str(done.id)),
        )
        assert res.status_code == 201
        assert res.data["column"] == str(done.id)
        assert res.data["status"] == "DONE"

    def test_create_with_foreign_column_rejected(self, api_client, mentor, learner):
        other = make_user("other@ex.com")
        foreign = make_task(other)
        foreign_col = foreign.column
        assign_mentor(user=learner, mentor=mentor)
        existing = make_task(learner)
        api_client.force_authenticate(mentor)
        res = api_client.post(
            TASKS,
            self.payload(existing, column=str(foreign_col.id)),
        )
        assert res.status_code == 400

    def test_create_on_draft_sprint_rejected(self, api_client, learner):
        from apps.goals.models import Goal, GoalStatus, Roadmap, RoadmapStatus, Sprint

        goal = Goal.objects.filter(user=learner).first() or Goal.objects.create(
            user=learner,
            title="G",
            current_level="BEGINNER",
            daily_availability_minutes=30,
            preferred_session_slot="EVENING",
            preferred_language="ENGLISH",
            status=GoalStatus.ACTIVE,
        )
        draft = Roadmap.objects.create(
            user=learner, goal=goal, status=RoadmapStatus.DRAFT, draft={}
        )
        sprint = Sprint.objects.create(roadmap=draft, title="S", order=1, start_day=1, end_day=7)
        api_client.force_authenticate(learner)
        res = api_client.post(
            TASKS,
            {"sprint": str(sprint.id), "title": "Nope nope", "day": 1},
        )
        assert res.status_code == 404


class TestCollaborativeEditing:
    def test_mentor_edits_fields_keeps_ownership(self, api_client, mentor, assigned):
        task = make_task(assigned)
        api_client.force_authenticate(mentor)
        res = api_client.patch(
            f"{TASKS}{task.id}/",
            {
                "title": "Renamed by mentor",
                "importance": "HIGH",
                "difficulty": "HARD",
                "estimated_minutes": 45,
                "acceptance_criteria": "Do it well",
            },
        )
        assert res.status_code == 200
        task.refresh_from_db()
        assert task.sprint.roadmap.user_id == assigned.id
        assert task.last_modified_by == mentor
        assert task.importance == "HIGH"
        assert task.difficulty == "HARD"

    def test_learner_column_moves_update_status(self, api_client, learner):
        task = make_task(learner, status=RoadmapTaskStatus.TODO)
        columns = list(learner.board_columns.order_by("position"))
        api_client.force_authenticate(learner)
        assert (
            api_client.patch(f"{TASKS}{task.id}/", {"column": str(columns[1].id)}).status_code
            == 200
        )
        assert (
            api_client.patch(f"{TASKS}{task.id}/", {"column": str(columns[2].id)}).status_code
            == 200
        )
        assert (
            api_client.patch(f"{TASKS}{task.id}/", {"column": str(columns[1].id)}).status_code
            == 200
        )  # reopen
        task.refresh_from_db()
        assert task.status == RoadmapTaskStatus.IN_PROGRESS
        assert task.last_modified_by == learner

    def test_mentor_can_move_task_to_done(self, api_client, mentor, assigned):
        task = make_task(assigned, status=RoadmapTaskStatus.TODO)
        done = BoardColumn.objects.get(owner=assigned, is_done=True)
        api_client.force_authenticate(mentor)
        res = api_client.patch(f"{TASKS}{task.id}/", {"column": str(done.id)})
        assert res.status_code == 200
        assert res.data["status"] == "DONE"

    def test_done_task_stays_done_without_explicit_change(self, api_client, mentor, assigned):
        task = make_task(assigned, status=RoadmapTaskStatus.DONE)
        api_client.force_authenticate(mentor)
        res = api_client.patch(f"{TASKS}{task.id}/", {"title": "Polish"})
        assert res.status_code == 200
        task.refresh_from_db()
        assert task.status == RoadmapTaskStatus.DONE


SPRINTS_URL = "/api/v1/tasks/sprints/"


class TestSprintOptions:
    """GET /api/v1/tasks/sprints/ — approved-roadmap sprint picker data."""

    def test_requires_auth(self, api_client):
        assert api_client.get(SPRINTS_URL).status_code == 401

    def test_lists_own_sprints_including_empty_weeks(self, api_client, learner):
        task = make_task(learner)
        sprint = task.sprint
        # An approved sprint with zero tasks must still be offered.
        Sprint.objects.create(
            roadmap=sprint.roadmap,
            title="S2",
            order=2,
            start_day=8,
            end_day=14,
        )
        api_client.force_authenticate(learner)
        res = api_client.get(SPRINTS_URL)
        assert res.status_code == 200
        ids = [s["id"] for s in res.json()]
        assert str(sprint.id) in ids
        assert len(ids) == 2
        assert res.json()[0]["order"] == sprint.order

    def test_empty_when_no_approved_roadmap(self, api_client, learner):
        api_client.force_authenticate(learner)
        res = api_client.get(SPRINTS_URL)
        assert res.status_code == 200
        assert res.json() == []

    def test_mentor_lists_assigned_learner_sprints(self, api_client, mentor, assigned):
        task = make_task(assigned)
        api_client.force_authenticate(mentor)
        res = api_client.get(SPRINTS_URL, {"user": str(assigned.id)})
        assert res.status_code == 200
        assert str(task.sprint_id) in [s["id"] for s in res.json()]

    def test_mentor_cannot_list_unassigned_sprints(self, api_client, mentor, learner):
        make_task(learner)
        api_client.force_authenticate(mentor)
        res = api_client.get(SPRINTS_URL, {"user": str(learner.id)})
        assert res.status_code == 404

    def test_admin_lists_any_learner_sprints(self, api_client, learner):
        task = make_task(learner)
        admin = make_user("admin@ex.com", role="ADMIN")
        api_client.force_authenticate(admin)
        res = api_client.get(SPRINTS_URL, {"user": str(learner.id)})
        assert res.status_code == 200
        assert str(task.sprint_id) in [s["id"] for s in res.json()]
