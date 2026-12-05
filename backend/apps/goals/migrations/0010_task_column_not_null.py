import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("goals", "0009_task_column"),
    ]

    operations = [
        migrations.AlterField(
            model_name="roadmaptask",
            name="column",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="tasks",
                to="board.boardcolumn",
            ),
        ),
    ]
