from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone
import uuid


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0013_membershippayment"),
    ]

    operations = [
        migrations.CreateModel(
            name="FavoriteBus",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("view_count", models.PositiveIntegerField(default=0)),
                ("last_viewed_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "bus",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="favorited_by_users",
                        to="core.bus",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="favorite_buses",
                        to="core.user",
                    ),
                ),
            ],
            options={
                "verbose_name": "Favorite Bus",
                "verbose_name_plural": "Favorite Buses",
                "db_table": "favorite_buses",
                "ordering": ["-view_count", "-last_viewed_at"],
                "unique_together": {("user", "bus")},
            },
        ),
    ]
