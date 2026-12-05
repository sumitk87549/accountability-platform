# Generated manually: adds RoadmapTask.column (dynamic board column FK)
# with a data migration that provisions default columns per learner and
# maps existing TODO/IN_PROGRESS/DONE statuses onto them.

import django.db.models.deletion
from django.db import migrations, models


def _ensure_default_columns(BoardColumn, owner):
    """Create the default To Do / In Progress / Done columns if missing."""
    existing = list(BoardColumn.objects.filter(owner=owner).order_by("position"))
    if existing:
        return existing
    specs = [
        ("To Do", "slate", 0, False),
        ("In Progress", "blue", 1, False),
        ("Done", "green", 2, True),
    ]
    return [
        BoardColumn.objects.create(
            owner_id=owner, name=name, color=color, position=pos, is_done=done
        )
        for name, color, pos, done in specs
    ]


def _column_for_status(columns, status):
    first = columns[0]
    done = next((c for c in columns if c.is_done), None)
    if status == "DONE":
        return done or first
    if status == "TODO":
        return first
    # IN_PROGRESS -> first non-done column after the first one.
    for c in columns[1:]:
        if not c.is_done:
            return c
    return done or first


def backfill_task_columns(apps, schema_editor):
    RoadmapTask = apps.get_model("goals", "RoadmapTask")
    BoardColumn = apps.get_model("board", "BoardColumn")

    owner_ids = (
        RoadmapTask.objects.filter(column__isnull=True)
        .values_list("sprint__roadmap__user_id", flat=True)
        .distinct()
    )
    for owner_id in owner_ids:
        owner = (
            RoadmapTask.objects.filter(sprint__roadmap__user_id=owner_id)
            .values_list("sprint__roadmap__user", flat=True)
            .first()
        )
        columns = _ensure_default_columns(BoardColumn, owner)
        tasks = RoadmapTask.objects.filter(
            sprint__roadmap__user_id=owner_id, column__isnull=True
        ).select_related("sprint__roadmap")
        for task in tasks:
            task.column = _column_for_status(columns, task.status)
            task.save(update_fields=["column"])


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("goals", "0008_task_attributes_and_goal_defaults"),
        ("board", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="roadmaptask",
            name="column",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="tasks",
                to="board.boardcolumn",
            ),
        ),
        migrations.RunPython(backfill_task_columns, noop),
    ]
