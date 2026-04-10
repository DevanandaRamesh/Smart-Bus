from django.db import migrations, models
import django.db.models.deletion
import uuid


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0012_savedroute_cancellation_reference"),
    ]

    operations = [
        migrations.CreateModel(
            name="MembershipPayment",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("plan_type", models.CharField(choices=[("regular", "Regular"), ("silver", "Silver"), ("gold", "Gold"), ("platinum", "Platinum")], max_length=20)),
                ("payment_method", models.CharField(choices=[("credit_card", "Credit Card"), ("debit_card", "Debit Card"), ("net_banking", "Net Banking"), ("upi", "UPI"), ("wallet", "Wallet")], max_length=20)),
                ("transaction_id", models.CharField(max_length=100, unique=True)),
                ("amount", models.DecimalField(decimal_places=2, max_digits=10)),
                ("payment_time", models.DateTimeField(auto_now_add=True)),
                ("is_successful", models.BooleanField(default=False)),
                ("gateway_response", models.JSONField(blank=True, default=dict)),
                ("membership", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="payments", to="core.membership")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="membership_payments", to="core.user")),
            ],
            options={
                "db_table": "membership_payments",
                "verbose_name": "Membership Payment",
                "verbose_name_plural": "Membership Payments",
            },
        ),
    ]
