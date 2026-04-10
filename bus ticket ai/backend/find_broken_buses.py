import os
import django
import sys

# Set up Django environment
sys.path.append(r'C:\Users\ADMIN\Downloads\bus  ai\bus ticket ai\backend')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bus_ticket_ai.settings')
django.setup()

from core.models import Bus, Route, BusSchedule
from django.utils import timezone
from datetime import timedelta

today = timezone.localdate()
next_week = today + timedelta(days=7)

buses = Bus.objects.filter(is_active=True)
broken_buses = []

for b in buses:
    schedules = BusSchedule.objects.filter(bus=b, departure_time__date__range=[today, next_week])
    if not schedules.exists():
        reason = "No Departure Time in Route" if b.route.departure_time is None else f"Frequency Mismatch? ({b.route.frequency})"
        broken_buses.append({
            'number': b.bus_number,
            'route': str(b.route),
            'reason': reason
        })

print(f"Buses with NO schedules for the next 7 days:")
for b in broken_buses:
    print(f"  - {b['number']} ({b['route']}): {b['reason']}")
