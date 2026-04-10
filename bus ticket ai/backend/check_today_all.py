import os
import django
import sys

# Set up Django environment
sys.path.append(r'C:\Users\ADMIN\Downloads\bus  ai\bus ticket ai\backend')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bus_ticket_ai.settings')
django.setup()

from core.models import Bus, Route, BusSchedule
from django.utils import timezone

today = timezone.localdate()
schedules_today = BusSchedule.objects.filter(departure_time__date=today)
print(f"Total schedules for {today}: {schedules_today.count()}")
for s in schedules_today:
    print(f"Bus: {s.bus.bus_number}, Route: {s.bus.route}")
