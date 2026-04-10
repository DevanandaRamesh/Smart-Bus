from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0010_alter_notification_notification_type"),
    ]

    operations = [
        migrations.AddField(
            model_name="bus",
            name="per_person_charge",
            field=models.DecimalField(
                blank=True,
                decimal_places=2,
                max_digits=10,
                null=True,
            ),
        ),
    ]
