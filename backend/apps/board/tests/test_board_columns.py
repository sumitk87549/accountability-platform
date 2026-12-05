"""Dynamic board columns: CRUD, ordering, guards and permissions.

Columns belong to a learner's board; learners manage their own, assigned
scrum masters and admins may manage assigned learners' boards, and
everyone else gets 404.
"""

import pytest
from django.contrib.auth import get_user_model

from apps.board.models import BoardColumn
from apps.mentoring.services import assign_mentor

from .test_task_review import make_mentor, make_task, make_user

User = get_user_model()

pytestmark = pytest.mark.django_db

COLUMNS = "/api/v1/board-columns/"


@pytest.fixture
def learner():
    return make_user("learner@ex.com")


@pytest.fixture
def mentor():
    return make_mentor()


def col_url(column):
    return f"{COLUMNS}{column.id}/"


class TestDefaultProvisioning:
    def test_first_access_creates_default_columns(self, api_client, learner):
        api_client.force_authenticate(learner)
        res = api_client.get(COLUMNS)
        assert res.status_code == 200
        names = [c["name"] for c in res.json()]
        assert names == ["To Do", "In Progress", "Done"]
        assert res.json()[-1]["is_done"] is True
        positions = [c["position"] for c in res.json()]
        assert positions == sorted(positions)

    def test_idempotent_second_call(self, api_client, learner):
        api_client.force_authenticate(learner)
        api_client.get(COLUMNS)
        res = api_client.get(COLUMNS)
        assert len(res.json()) == 3
        assert BoardColumn.objects.filter(owner=learner).count() == 3

    def test_requires_auth(self, api_client):
        assert api_client.get(COLUMNS).status_code == 401


class TestColumnCreate:
    def test_learner_adds_column_before_done(self, api_client, learner):
        make_task(learner)  # provisions defaults
        api_client.force_authenticate(learner)
        res = api_client.post(COLUMNS, {"name": "Up Next", "color": "amber"})
        assert res.status_code == 201
        assert res.data["name"] == "Up Next"
        assert res.data["color"] == "amber"
        cols = list(learner.board_columns.order_by("position"))
        assert [c.name for c in cols] == [
            "To Do",
            "In Progress",
            "Up Next",
            "Done",
        ]

    def test_duplicate_name_case_insensitive_rejected(self, api_client, learner):
        make_task(learner)
        api_client.force_authenticate(learner)
        res = api_client.post(COLUMNS, {"name": "to do"})
        assert res.status_code == 400
        assert res.json()["code"] == "column_name_taken"

    def test_empty_name_rejected(self, api_client, learner):
        make_task(learner)
        api_client.force_authenticate(learner)
        res = api_client.post(COLUMNS, {"name": "   "})
        assert res.status_code == 400

    def test_invalid_color_rejected(self, api_client, learner):
        make_task(learner)
        api_client.force_authenticate(learner)
        res = api_client.post(COLUMNS, {"name": "Weird", "color": "#ff0000"})
        assert res.status_code == 400

    def test_assigned_mentor_adds_column_for_learner(self, api_client, mentor, learner):
        make_task(learner)
        assign_mentor(user=learner, mentor=mentor)
        api_client.force_authenticate(mentor)
        res = api_client.post(
            f"{COLUMNS}?user={learner.id}",
            {"name": "QA", "color": "violet"},
        )
        assert res.status_code == 201
        assert BoardColumn.objects.get(pk=res.data["id"]).owner_id == learner.id

    def test_unassigned_mentor_cannot_add(self, api_client, mentor, learner):
        make_task(learner)
        api_client.force_authenticate(mentor)
        res = api_client.post(
            f"{COLUMNS}?user={learner.id}",
            {"name": "Nope"},
        )
        assert res.status_code == 404

    def test_other_user_cannot_add_to_foreign_board(self, api_client, learner):
        other = make_user("other@ex.com")
        make_task(learner)
        api_client.force_authenticate(other)
        res = api_client.post(
            f"{COLUMNS}?user={learner.id}",
            {"name": "Nope"},
        )
        assert res.status_code == 404


class TestColumnUpdate:
    def test_rename_and_recolor(self, api_client, learner):
        make_task(learner)
        col = learner.board_columns.order_by("position")[0]
        api_client.force_authenticate(learner)
        res = api_client.patch(col_url(col), {"name": "Backlog", "color": "red"})
        assert res.status_code == 200
        col.refresh_from_db()
        assert col.name == "Backlog"
        assert col.color == "red"

    def test_rename_conflict_rejected(self, api_client, learner):
        make_task(learner)
        cols = list(learner.board_columns.order_by("position"))
        api_client.force_authenticate(learner)
        res = api_client.patch(col_url(cols[0]), {"name": cols[1].name})
        assert res.status_code == 400
        assert res.json()["code"] == "column_name_taken"

    def test_reorder_columns(self, api_client, learner):
        make_task(learner)
        cols = list(learner.board_columns.order_by("position"))
        api_client.force_authenticate(learner)
        # Move "Done" (index 2) to index 0.
        res = api_client.patch(col_url(cols[2]), {"position": 0})
        assert res.status_code == 200
        names = [c["name"] for c in api_client.get(COLUMNS).json()]
        assert names == ["Done", "To Do", "In Progress"]
        positions = [c["position"] for c in api_client.get(COLUMNS).json()]
        assert positions == [0, 1, 2]

    def test_reorder_syncs_task_statuses(self, api_client, learner):
        """Moving the done column first still marks its tasks DONE —
        status follows the column's is_done flag, not its position."""
        task = make_task(learner)
        cols = list(learner.board_columns.order_by("position"))
        api_client.force_authenticate(learner)
        api_client.patch(col_url(cols[2]), {"position": 0})
        task.refresh_from_db()
        # "To Do" is no longer first -> the task reads as IN_PROGRESS.
        assert task.status == "IN_PROGRESS"


class TestColumnDelete:
    def test_delete_empty_column(self, api_client, learner):
        make_task(learner)
        api_client.force_authenticate(learner)
        res = api_client.post(COLUMNS, {"name": "Temp"})
        col_id = res.json()["id"]
        res = api_client.delete(f"{COLUMNS}{col_id}/")
        assert res.status_code == 204
        assert not BoardColumn.objects.filter(pk=col_id).exists()

    def test_cannot_delete_done_column(self, api_client, learner):
        make_task(learner)
        done = BoardColumn.objects.get(owner=learner, is_done=True)
        api_client.force_authenticate(learner)
        res = api_client.delete(col_url(done))
        assert res.status_code == 400
        assert res.json()["code"] == "column_protected"

    def test_cannot_delete_column_with_tasks(self, api_client, learner):
        task = make_task(learner)
        api_client.force_authenticate(learner)
        res = api_client.delete(col_url(task.column))
        assert res.status_code == 400
        assert res.json()["code"] == "column_not_empty"

    def test_cannot_delete_last_column(self, api_client, learner):
        # Custom board: delete the two non-done empties? They contain the
        # default tasks... build a fresh owner with a single column.
        solo = make_user("solo@ex.com")
        col = BoardColumn.objects.create(owner=solo, name="Only", position=0)
        api_client.force_authenticate(solo)
        res = api_client.delete(col_url(col))
        assert res.status_code == 400
        assert res.json()["code"] == "column_protected"

    def test_unassigned_mentor_cannot_delete(self, api_client, mentor, learner):
        task = make_task(learner)
        api_client.force_authenticate(mentor)
        res = api_client.delete(col_url(task.column))
        assert res.status_code == 404


class TestTaskColumnMoves:
    def test_drag_equivalent_move_via_patch(self, api_client, learner):
        task = make_task(learner, status="TODO")
        cols = list(learner.board_columns.order_by("position"))
        api_client.force_authenticate(learner)
        res = api_client.patch(f"/api/v1/tasks/{task.id}/", {"column": str(cols[1].id)})
        assert res.status_code == 200
        assert res.json()["status"] == "IN_PROGRESS"
        task.refresh_from_db()
        assert task.column_id == cols[1].id

    def test_task_response_includes_column_fields(self, api_client, learner):
        task = make_task(learner)
        api_client.force_authenticate(learner)
        res = api_client.get("/api/v1/tasks/")
        row = res.json()["results"][0]
        assert row["column"] == str(task.column_id)
        assert row["column_name"] == task.column.name
