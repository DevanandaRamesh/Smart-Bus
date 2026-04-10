from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone
import uuid


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0015_peakday_remove_pricingrule_actions_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="peakday",
            name="metadata",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name="peakday",
            name="source",
            field=models.CharField(default="calendar", max_length=50),
        ),
        migrations.AddField(
            model_name="peakday",
            name="window_end",
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="peakday",
            name="window_start",
            field=models.DateField(blank=True, null=True),
        ),
        migrations.CreateModel(
            name="DynamicPricingSnapshot",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("snapshot_date", models.DateField(default=django.utils.timezone.localdate)),
                ("travel_date", models.DateField()),
                ("event_date", models.DateField(blank=True, null=True)),
                ("event_name", models.CharField(blank=True, max_length=150)),
                ("event_type", models.CharField(blank=True, max_length=30)),
                (
                    "event_phase",
                    models.CharField(
                        choices=[
                            ("normal", "Normal"),
                            ("pre_event", "Pre Event"),
                            ("event_day", "Event Day"),
                            ("post_event", "Post Event"),
                        ],
                        default="normal",
                        max_length=20,
                    ),
                ),
                ("days_to_event", models.IntegerField(blank=True, null=True)),
                ("base_price", models.DecimalField(decimal_places=2, max_digits=10)),
                ("dynamic_price", models.DecimalField(decimal_places=2, max_digits=10)),
                (
                    "adjustment_amount",
                    models.DecimalField(decimal_places=2, default=0, max_digits=10),
                ),
                (
                    "adjustment_ratio",
                    models.DecimalField(decimal_places=4, default=0, max_digits=6),
                ),
                ("demand_level", models.CharField(blank=True, max_length=30)),
                (
                    "seat_availability_ratio",
                    models.DecimalField(decimal_places=4, default=0, max_digits=6),
                ),
                (
                    "route_popularity_multiplier",
                    models.DecimalField(decimal_places=4, default=0, max_digits=6),
                ),
                ("warning_message", models.CharField(blank=True, max_length=255)),
                ("countdown_label", models.CharField(blank=True, max_length=120)),
                ("pricing_metadata", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "peak_day",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="pricing_snapshots",
                        to="core.peakday",
                    ),
                ),
                (
                    "route",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="pricing_snapshots",
                        to="core.route",
                    ),
                ),
                (
                    "schedule",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="pricing_snapshots",
                        to="core.busschedule",
                    ),
                ),
            ],
            options={
                "verbose_name": "Dynamic Pricing Snapshot",
                "verbose_name_plural": "Dynamic Pricing Snapshots",
                "db_table": "dynamic_pricing_snapshots",
                "ordering": ["-snapshot_date", "travel_date", "schedule__departure_time"],
                "unique_together": {("schedule", "snapshot_date")},
            },
        ),
    ]
