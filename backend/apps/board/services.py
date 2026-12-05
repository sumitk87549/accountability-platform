"""Business rules for board tasks and columns. Views stay thin (§5).

Boards are dynamic: each learner owns an ordered list of `BoardColumn`s.
A task's `column` is its board position; its legacy `status` is derived —
the done column yields DONE, the first column yields TODO, everything in
between yields IN_PROGRESS — so reporting (accountability, streaks, AI
prompts) keeps working unchanged.

Column guards: names unique per owner (case-insensitive), the done column
and the last remaining column can never be deleted, and a column that
still holds tasks cannot be deleted (PROTECT + service check).
"""

from django.db import IntegrityError, transaction
from django.db.models import F

from apps.goals.models import (
    RoadmapTask,
    RoadmapTaskStatus,
    Sprint,
)

from .models import BoardColumn, BoardColumnColor

EDITABLE_FIELDS = {
    "title",
    "description",
    "estimated_minutes",
    "acceptance_criteria",
    "importance",
    "difficulty",
}

# (name, color, is_done) — provisioned lazily for boards that have none.
DEFAULT_COLUMNS = (
    ("To Do", BoardColumnColor.SLATE, False),
    ("In Progress", BoardColumnColor.BLUE, False),
    ("Done", BoardColumnColor.GREEN, True),
)


class ColumnNameTaken(Exception):
    """Another column on this board already uses the name."""


class ColumnNotEmpty(Exception):
    """The column still holds tasks — move them before deleting."""


class ColumnProtected(Exception):
    """The done column or the last remaining column cannot be deleted."""


class ColumnOwnerMismatch(Exception):
    """The column belongs to a different board than the task."""


@transaction.atomic
def ensure_default_columns(user) -> list[BoardColumn]:
    """Return the owner's ordered columns, provisioning defaults if empty.

    Idempotent and safe to call on every board read — existing boards are
    returned untouched.
    """
    columns = list(user.board_columns.order_by("position", "created_at"))
    if columns:
        return columns
    return [
        BoardColumn.objects.create(
            owner=user, name=name, color=color, position=pos, is_done=is_done
        )
        for pos, (name, color, is_done) in enumerate(DEFAULT_COLUMNS)
    ]


def column_for_status(owner, status: str) -> BoardColumn:
    """Canonical column matching a legacy status — used by seeds/tests
    and anywhere a task must be created directly with a given status."""
    columns = ensure_default_columns(owner)
    if status == RoadmapTaskStatus.DONE:
        return next((c for c in reversed(columns) if c.is_done), columns[-1])
    if status == RoadmapTaskStatus.IN_PROGRESS:
        for c in columns[1:]:
            if not c.is_done:
                return c
        return columns[-1]
    return columns[0]


def ordered_columns(user) -> list[BoardColumn]:
    return list(user.board_columns.order_by("position", "created_at"))


def derive_status(column: BoardColumn, columns: list[BoardColumn]) -> str:
    """Map a column position onto the legacy task status."""
    if column.is_done:
        return RoadmapTaskStatus.DONE
    if columns and column.pk == columns[0].pk:
        return RoadmapTaskStatus.TODO
    return RoadmapTaskStatus.IN_PROGRESS


def _status_for(column: BoardColumn) -> str:
    return derive_status(column, ordered_columns(column.owner))


def sync_task_statuses(user) -> None:
    """Recompute `status` for every task on the owner's board.

    Needed after structural column changes (reorder, done-flag moves)
    where positions — not individual task moves — changed the mapping.
    """
    columns = ordered_columns(user)
    if not columns:
        return
    status_by_column = {c.pk: derive_status(c, columns) for c in columns}
    tasks = RoadmapTask.objects.filter(sprint__roadmap__user=user).select_related("column")
    for task in tasks:
        new_status = status_by_column.get(task.column_id)
        if new_status and new_status != task.status:
            task.status = new_status
            task.save(update_fields=["status", "updated_at"])


# ---------------------------------------------------------------------------
# Column CRUD
# ---------------------------------------------------------------------------


def _validate_name(owner, name: str, exclude_id=None) -> str:
    name = name.strip()
    if not name:
        raise ValueError("Column name cannot be empty.")
    qs = owner.board_columns.filter(name__iexact=name)
    if exclude_id is not None:
        qs = qs.exclude(pk=exclude_id)
    if qs.exists():
        raise ColumnNameTaken("A column with this name already exists.")
    return name


@transaction.atomic
def create_column(*, owner, name: str, color: str, actor=None) -> BoardColumn:
    """Append a column before the done column so Done stays last."""
    name = _validate_name(owner, name)
    columns = ordered_columns(owner)
    if not columns:
        ensure_default_columns(owner)
        columns = ordered_columns(owner)

    done = next((c for c in columns if c.is_done), None)
    insert_at = done.position if done else (columns[-1].position + 1)
    owner.board_columns.filter(position__gte=insert_at).update(position=F("position") + 1)
    try:
        return BoardColumn.objects.create(
            owner=owner,
            name=name,
            color=color,
            position=insert_at,
        )
    except IntegrityError as exc:
        raise ColumnNameTaken("A column with this name already exists.") from exc


@transaction.atomic
def update_column(*, column: BoardColumn, data: dict) -> BoardColumn:
    """Rename, recolor or reposition a column.

    `position` is a target index into the owner's ordered column list —
    the column is removed and re-inserted there, then positions are
    renormalized to 0..n-1. Afterwards task statuses are re-synced since
    the first column may have changed.
    """
    reorder = "position" in data
    if "name" in data:
        column.name = _validate_name(column.owner, data["name"], exclude_id=column.pk)
    if "color" in data:
        column.color = data["color"]
    column.save()

    if reorder:
        _reorder_column(column.owner, column, int(data["position"]))
        sync_task_statuses(column.owner)
    return column


def _reorder_column(owner, column: BoardColumn, target_index: int) -> None:
    columns = ordered_columns(owner)
    rest = [c for c in columns if c.pk != column.pk]
    index = max(0, min(target_index, len(rest)))
    rest.insert(index, column)
    for pos, col in enumerate(rest):
        if col.position != pos:
            col.position = pos
            col.save(update_fields=["position", "updated_at"])


@transaction.atomic
def delete_column(*, column: BoardColumn) -> None:
    """Delete an empty, non-done, non-last column."""
    if column.is_done:
        raise ColumnProtected("The done column cannot be deleted.")
    if column.tasks.exists():
        raise ColumnNotEmpty("Move this column's tasks elsewhere before deleting it.")
    owner = column.owner
    if owner.board_columns.count() <= 1:
        raise ColumnProtected("A board must keep at least one column.")
    was_first = ordered_columns(owner)[0].pk == column.pk
    column.delete()
    # Renormalize positions and re-sync statuses (first column may change).
    for pos, col in enumerate(ordered_columns(owner)):
        if col.position != pos:
            col.position = pos
            col.save(update_fields=["position", "updated_at"])
    if was_first:
        sync_task_statuses(owner)


# ---------------------------------------------------------------------------
# Task writes
# ---------------------------------------------------------------------------


@transaction.atomic
def update_task(*, task: RoadmapTask, data: dict, actor=None) -> RoadmapTask:
    """Apply validated field edits and an optional column move.

    `data` comes from TaskUpdateSerializer.validated_data — `column` is a
    BoardColumn resolved by the view (same owner enforced in
    move_task_to_column). Ownership never changes.
    """
    column = data.pop("column", None)
    for field, value in data.items():
        if field in EDITABLE_FIELDS:
            setattr(task, field, value)

    task.last_modified_by = actor
    moved_to_done = False
    if column is not None:
        if column.owner_id != task.sprint.roadmap.user_id:
            raise ColumnOwnerMismatch("The column belongs to a different board.")
        if task.column_id != column.pk:
            moved_to_done = column.is_done and not task.column.is_done
            task.column = column
            task.status = _status_for(column)
    task.save()
    if actor is not None and actor.pk != task.sprint.roadmap.user_id:
        if moved_to_done:
            _notify_task_done(task=task, actor=actor)
    return task


def _notify_task_done(*, task: RoadmapTask, actor) -> None:
    """A non-owner (pace partner/admin) moved the task into the done
    column — a meaningful event worth surfacing to the learner."""
    from apps.notifications.models import NotificationType
    from apps.notifications.services import notify

    transaction.on_commit(
        lambda: notify(
            recipient=task.sprint.roadmap.user,
            type=NotificationType.TASK_DONE,
            title="A task was marked done for you",
            message=(
                f"{actor.get_full_name() or actor.email} moved "
                f"'{task.title}' to your done column."
            ),
            link="/board",
            dedupe_key=f"task-done:{task.pk}",
        )
    )


@transaction.atomic
def create_task(
    *, sprint: Sprint, data: dict, actor=None, column: BoardColumn | None = None
) -> RoadmapTask:
    """Create a task on an APPROVED roadmap's sprint.

    `order` takes the next free slot in the sprint; ownership comes from
    the sprint's roadmap, never from the client. The task lands in the
    first board column (TODO semantics) unless `column` is given.
    """
    owner = sprint.roadmap.user
    columns = ensure_default_columns(owner)
    if column is None:
        column = columns[0]
    elif column.owner_id != owner.pk:
        raise ColumnOwnerMismatch("The column belongs to a different board.")

    last_order = sprint.tasks.order_by("-order").values_list("order", flat=True).first()
    goal = sprint.roadmap.goal
    task = RoadmapTask.objects.create(
        sprint=sprint,
        title=data["title"],
        description=data.get("description", ""),
        day=data["day"],
        order=(last_order or 0) + 1,
        estimated_minutes=(
            data.get("estimated_minutes") or getattr(goal, "default_task_minutes", None) or 30
        ),
        importance=data.get("importance", "NORMAL"),
        difficulty=(
            data.get("difficulty") or getattr(goal, "default_task_difficulty", None) or "MEDIUM"
        ),
        acceptance_criteria=data.get("acceptance_criteria", ""),
        column=column,
        status=derive_status(column, columns),
        last_modified_by=actor,
    )
    if actor is not None and actor.pk != owner.pk:
        _notify_task_assigned(task=task, actor=actor)
    return task


def _notify_task_assigned(*, task: RoadmapTask, actor) -> None:
    """A pace partner/admin added a task to the learner's board."""
    from apps.notifications.models import NotificationType
    from apps.notifications.services import notify

    transaction.on_commit(
        lambda: notify(
            recipient=task.sprint.roadmap.user,
            type=NotificationType.TASK_ASSIGNED,
            title="A new task is on your board",
            message=(
                f"{actor.get_full_name() or actor.email} added "
                f"'{task.title}' to your board."
            ),
            link="/board",
            dedupe_key=f"task-assigned:{task.pk}",
        )
    )
