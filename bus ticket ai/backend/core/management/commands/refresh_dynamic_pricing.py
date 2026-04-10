from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from services.pricing_service import DynamicPricingService


class Command(BaseCommand):
    help = "Refresh daily dynamic pricing snapshots using holiday and demand signals."

    def add_arguments(self, parser):
        parser.add_argument(
            "--days",
            type=int,
            default=30,
            help="Number of upcoming days to refresh. Default: 30",
        )

    def handle(self, *args, **options):
        days = max(int(options.get("days") or 30), 1)
        start_day = timezone.localdate()
        end_day = start_day + timedelta(days=days)

        service = DynamicPricingService()
        refreshed = service.refresh_daily_price_snapshots(
            start_day=start_day,
            end_day=end_day,
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Refreshed dynamic pricing snapshots for {refreshed} schedules."
            )
        )
