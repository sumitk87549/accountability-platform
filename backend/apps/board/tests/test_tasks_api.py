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

User = get_user_model()

pytestmark = pytest.mark.django_db


def make_user(email):
    return User.objects.create_user(email=email, password="x" * 12)


def make_goal(user):
    return Goal.objects.create(
        user=user,
        title="Learn Django",
        current_level="BEGINNER",
        daily_availability_minutes=45,
        preferred_session_slot="EVENING",
        preferred_language="ENGLISH",
        status=GoalStatus.ACTIVE,
    )


def make_roadmap(user, goal=None, status=RoadmapStatus.APPROVED):
    return Roadmap.objects.create(
        user=user,
        goal=goal or make_goal(user),
        status=status,
        draft={},
    )


def make_sprint(roadmap, order=1):
    return Sprint.objects.create(
        roadmap=roadmap,
        title=f"Sprint {order}",
        order=order,
        start_day=(order - 1) * 7 + 1,
        end_day=order * 7,
    )


def make_task(sprint, *, status=RoadmapTaskStatus.TODO, title="Task", order=0):
    owner = sprint.roadmap.user
    return RoadmapTask.objects.create(
        sprint=sprint,
        title=title,
        description="desc",
        day=1,
        order=order,
        estimated_minutes=30,
        acceptance_criteria="done thing",
        status=status,
        column=column_for_status(owner, status),
    )


@pytest.fixture
def user():
    return make_user("learner@example.com")


@pytest.fixture
def other_user():
    return make_user("other@example.com")


@pytest.fixture
def roadmap(user):
    return make_roadmap(user)


@pytest.fixture
def sprint(roadmap):
    return make_sprint(roadmap)


@pytest.fixture
def task(sprint):
    return make_task(sprint)


class TestTaskList:
    def test_requires_auth(self, api_client):
        assert api_client.get("/api/v1/tasks/").status_code == 401

    def test_empty_when_no_approved_roadmap(self, api_client, user):
        api_client.force_authenticate(user)
        resp = api_client.get("/api/v1/tasks/")
        assert resp.status_code == 200
        assert resp.json()["results"] == []

    def test_lists_own_tasks(self, api_client, user, task, sprint):
        make_task(sprint, title="Second", order=1)
        api_client.force_authenticate(user)
        resp = api_client.get("/api/v1/tasks/")
        assert resp.status_code == 200
        results = resp.json()["results"]
        assert len(results) == 2
        assert results[0]["title"] in {"Task", "Second"}
        assert results[0]["sprint"] == str(sprint.id)
        assert results[0]["sprint_order"] == 1
        assert results[0]["roadmap"]

    def test_excludes_other_users_tasks(self, api_client, user, other_user, task):
        other_roadmap = make_roadmap(other_user)
        other_sprint = make_sprint(other_roadmap)
        make_task(other_sprint, title="Not yours")
        api_client.force_authenticate(user)
        resp = api_client.get("/api/v1/tasks/")
        titles = [t["title"] for t in resp.json()["results"]]
        assert "Not yours" not in titles
        assert "Task" in titles

    def test_excludes_draft_roadmap_tasks(self, api_client, user, other_user):
        draft_roadmap = make_roadmap(user, status=RoadmapStatus.DRAFT)
        draft_sprint = make_sprint(draft_roadmap)
        make_task(draft_sprint, title="Draft task")
        api_client.force_authenticate(user)
        resp = api_client.get("/api/v1/tasks/")
        assert all(t["title"] != "Draft task" for t in resp.json()["results"])

    def test_excludes_superseded_roadmap_tasks(self, api_client, user):
        """Learner dashboard progress must only count the ACTIVE approved
        roadmap — replaced (SUPERSEDED) roadmaps keep history but are
        excluded from the board."""
        goal = make_goal(user)
        old = make_roadmap(user, goal=goal)
        old_sprint = make_sprint(old)
        make_task(old_sprint, title="Old plan task")
        # Simulate approval of a revised roadmap: old -> SUPERSEDED,
        # new -> APPROVED for the same goal.
        Roadmap.objects.filter(pk=old.pk).update(status=RoadmapStatus.SUPERSEDED)
        new = make_roadmap(user, goal=goal)
        new_sprint = make_sprint(new)
        make_task(new_sprint, title="Current task")

        api_client.force_authenticate(user)
        resp = api_client.get("/api/v1/tasks/")
        titles = [t["title"] for t in resp.json()["results"]]
        assert "Old plan task" not in titles
        assert "Current task" in titles

    def test_filter_by_sprint(self, api_client, user, roadmap):
        s1 = make_sprint(roadmap, order=1)
        s2 = make_sprint(roadmap, order=2)
        make_task(s1, title="In sprint 1")
        make_task(s2, title="In sprint 2")
        api_client.force_authenticate(user)
        resp = api_client.get(f"/api/v1/tasks/?sprint={s2.id}")
        results = resp.json()["results"]
        assert [t["title"] for t in results] == ["In sprint 2"]

    def test_filter_by_status(self, api_client, user, sprint):
        make_task(sprint, title="Todo one", status=RoadmapTaskStatus.TODO, order=0)
        make_task(sprint, title="Doing", status=RoadmapTaskStatus.IN_PROGRESS, order=1)
        api_client.force_authenticate(user)
        resp = api_client.get("/api/v1/tasks/?status=IN_PROGRESS")
        results = resp.json()["results"]
        assert [t["title"] for t in results] == ["Doing"]


class TestTaskDetail:
    def test_get_own_task(self, api_client, user, task):
        api_client.force_authenticate(user)
        resp = api_client.get(f"/api/v1/tasks/{task.id}/")
        assert resp.status_code == 200
        assert resp.json()["title"] == "Task"
        assert resp.json()["status"] == "TODO"

    def test_get_requires_auth(self, api_client, task):
        assert api_client.get(f"/api/v1/tasks/{task.id}/").status_code == 401

    def test_get_other_users_task_404(self, api_client, user, other_user):
        other_roadmap = make_roadmap(other_user)
        other_sprint = make_sprint(other_roadmap)
        other_task = make_task(other_sprint)
        api_client.force_authenticate(user)
        resp = api_client.get(f"/api/v1/tasks/{other_task.id}/")
        assert resp.status_code == 404


def board_columns(user):
    return list(user.board_columns.order_by("position"))


class TestTaskUpdate:
    def test_patch_requires_auth(self, api_client, task, user):
        col = board_columns(user)[1]
        resp = api_client.patch(f"/api/v1/tasks/{task.id}/", {"column": str(col.id)})
        assert resp.status_code == 401

    def test_move_to_middle_column_sets_in_progress(self, api_client, user, task):
        middle = board_columns(user)[1]
        api_client.force_authenticate(user)
        resp = api_client.patch(f"/api/v1/tasks/{task.id}/", {"column": str(middle.id)})
        assert resp.status_code == 200
        assert resp.json()["status"] == "IN_PROGRESS"
        assert resp.json()["column"] == str(middle.id)
        task.refresh_from_db()
        assert task.status == RoadmapTaskStatus.IN_PROGRESS
        assert task.column_id == middle.id

    def test_move_to_done_column_completes(self, api_client, user, task):
        done = board_columns(user)[2]
        api_client.force_authenticate(user)
        resp = api_client.patch(f"/api/v1/tasks/{task.id}/", {"column": str(done.id)})
        assert resp.status_code == 200
        assert resp.json()["status"] == "DONE"

    def test_reopen_from_done_returns_to_work_column(self, api_client, user, sprint):
        done_task = make_task(sprint, status=RoadmapTaskStatus.DONE, title="was done", order=50)
        middle = board_columns(user)[1]
        api_client.force_authenticate(user)
        resp = api_client.patch(
            f"/api/v1/tasks/{done_task.id}/",
            {"column": str(middle.id)},
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "IN_PROGRESS"

    def test_move_back_to_first_column_marks_todo(self, api_client, user, sprint):
        working = make_task(
            sprint,
            status=RoadmapTaskStatus.IN_PROGRESS,
            title="working",
            order=51,
        )
        first = board_columns(user)[0]
        api_client.force_authenticate(user)
        resp = api_client.patch(
            f"/api/v1/tasks/{working.id}/",
            {"column": str(first.id)},
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "TODO"

    def test_same_column_is_noop(self, api_client, user, task):
        first = board_columns(user)[0]
        api_client.force_authenticate(user)
        resp = api_client.patch(f"/api/v1/tasks/{task.id}/", {"column": str(first.id)})
        assert resp.status_code == 200
        assert resp.json()["status"] == "TODO"

    def test_unknown_column_rejected(self, api_client, user, task):
        api_client.force_authenticate(user)
        resp = api_client.patch(
            f"/api/v1/tasks/{task.id}/",
            {"column": "00000000-0000-0000-0000-000000000000"},
        )
        assert resp.status_code == 400

    def test_other_boards_column_rejected(self, api_client, user, task, other_user):
        foreign = column_for_status(other_user, RoadmapTaskStatus.TODO)
        api_client.force_authenticate(user)
        resp = api_client.patch(f"/api/v1/tasks/{task.id}/", {"column": str(foreign.id)})
        # Out-of-scope columns 404 like other people's tasks.
        assert resp.status_code == 404
        task.refresh_from_db()
        assert task.column_id != foreign.id

    def test_edit_fields(self, api_client, user, task):
        api_client.force_authenticate(user)
        resp = api_client.patch(
            f"/api/v1/tasks/{task.id}/",
            {
                "title": "Better title",
                "description": "More detail",
                "estimated_minutes": 45,
                "acceptance_criteria": "Shipped it",
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["title"] == "Better title"
        assert body["estimated_minutes"] == 45
        task.refresh_from_db()
        assert task.acceptance_criteria == "Shipped it"

    def test_cannot_change_structural_fields(self, api_client, user, task, roadmap):
        original_sprint_id = task.sprint_id
        other_sprint = make_sprint(roadmap, order=2)
        api_client.force_authenticate(user)
        resp = api_client.patch(
            f"/api/v1/tasks/{task.id}/",
            {
                "sprint": str(other_sprint.id),
                "roadmap": str(roadmap.id),
                "day": 20,
                "order": 5,
            },
        )
        assert resp.status_code == 200
        task.refresh_from_db()
        # Structural fields are ignored entirely.
        assert task.sprint_id == original_sprint_id
        assert task.day == 1
        assert task.order == 0

    def test_invalid_column_uuid_rejected(self, api_client, user, task):
        api_client.force_authenticate(user)
        resp = api_client.patch(f"/api/v1/tasks/{task.id}/", {"column": "not-a-uuid"})
        assert resp.status_code == 400

    def test_patch_other_users_task_404(self, api_client, user, other_user):
        other_roadmap = make_roadmap(other_user)
        other_sprint = make_sprint(other_roadmap)
        other_task = make_task(other_sprint)
        api_client.force_authenticate(user)
        resp = api_client.patch(f"/api/v1/tasks/{other_task.id}/", {"status": "IN_PROGRESS"})
        assert resp.status_code == 404
        other_task.refresh_from_db()
        assert other_task.status == RoadmapTaskStatus.TODO

    def test_patch_importance_and_difficulty(self, api_client, user, task):
        api_client.force_authenticate(user)
        resp = api_client.patch(
            f"/api/v1/tasks/{task.id}/",
            {"importance": "CRITICAL", "difficulty": "HARD"},
        )
        assert resp.status_code == 200
        assert resp.json()["importance"] == "CRITICAL"
        assert resp.json()["difficulty"] == "HARD"
        task.refresh_from_db()
        assert task.importance == "CRITICAL"
        assert task.difficulty == "HARD"

    def test_patch_invalid_importance_rejected(self, api_client, user, task):
        api_client.force_authenticate(user)
        resp = api_client.patch(f"/api/v1/tasks/{task.id}/", {"importance": "URGENT"})
        assert resp.status_code == 400

    def test_patch_invalid_difficulty_rejected(self, api_client, user, task):
        api_client.force_authenticate(user)
        resp = api_client.patch(f"/api/v1/tasks/{task.id}/", {"difficulty": "IMPOSSIBLE"})
        assert resp.status_code == 400

    def test_attributes_in_list_response(self, api_client, user, task):
        api_client.force_authenticate(user)
        resp = api_client.get("/api/v1/tasks/")
        result = resp.json()["results"][0]
        assert result["importance"] == "NORMAL"
        assert result["difficulty"] == "MEDIUM"

    def test_patch_field_validation(self, api_client, user, task):
        api_client.force_authenticate(user)
        resp = api_client.patch(f"/api/v1/tasks/{task.id}/", {"estimated_minutes": 1})
        assert resp.status_code == 400
        resp = api_client.patch(
            f"/api/v1/tasks/{task.id}/",
            {"column": "00000000-0000-0000-0000-000000000000"},
        )
        assert resp.status_code == 400

    def test_legacy_status_write_rejected(self, api_client, user, task):
        api_client.force_authenticate(user)
        resp = api_client.patch(f"/api/v1/tasks/{task.id}/", {"status": "REVIEW"})
        assert resp.status_code == 400
        assert resp.json()["code"] == "field_not_writable"
        task.refresh_from_db()
        assert task.status == RoadmapTaskStatus.TODO
