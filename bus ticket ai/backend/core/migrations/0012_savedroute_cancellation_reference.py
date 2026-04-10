from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone
import uuid


def backfill_saved_routes(apps, schema_editor):
    Booking = apps.get_model("core", "Booking")
    SavedRoute = apps.get_model("core", "SavedRoute")

    bookings = Booking.objects.select_related("user", "schedule__bus__route").filter(
        booking_status__in=["confirmed", "completed", "cancelled"]
    )
    for booking in bookings:
        schedule = getattr(booking, "schedule", None)
        bus = getattr(schedule, "bus", None) if schedule else None
        route = getattr(bus, "route", None) if bus else None
        if not route or not booking.user_id:
            continue

        source = str(route.source or "").strip().title()
        destination = str(route.destination or "").strip().title()
        if not source or not destination:
            continue

        SavedRoute.objects.update_or_create(
            user_id=booking.user_id,
            source=source,
            destination=destination,
            defaults={
                "route_id": route.id,
                "created_from_booking": True,
                "last_used_at": booking.booking_time,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0011_bus_per_person_charge"),
    ]

    operations = [
        migrations.CreateModel(
            name="SavedRoute",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("source", models.CharField(max_length=100)),
                ("destination", models.CharField(max_length=100)),
                ("created_from_booking", models.BooleanField(default=False)),
                ("last_used_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "route",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="saved_by_users",
                        to="core.route",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="saved_routes",
                        to="core.user",
                    ),
                ),
            ],
            options={
                "verbose_name": "Saved Route",
                "verbose_name_plural": "Saved Routes",
                "db_table": "saved_routes",
                "ordering": ["-last_used_at", "source", "destination"],
                "unique_together": {("user", "source", "destination")},
            },
        ),
        migrations.AddField(
            model_name="cancellation",
            name="cancellation_reference",
            field=models.CharField(blank=True, default="", max_length=24, unique=True),
            preserve_default=False,
        ),
        migrations.RunPython(backfill_saved_routes, migrations.RunPython.noop),
    ]
