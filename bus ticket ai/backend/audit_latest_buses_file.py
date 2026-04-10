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
new_buses = Bus.objects.all().order_by('-created_at')[:20]
with open(r'C:\Users\ADMIN\Downloads\bus  ai\bus ticket ai\backend\bus_audit_report.txt', 'w') as f:
    f.write("Latest 20 Buses Added:\n")
    for b in new_buses:
        f.write(f"Number: {b.bus_number}, Route: {b.route}, Route ID: {b.route.id}\n")
        f.write(f"  Route Dept: {b.route.departure_time}, Route Freq: {b.route.frequency}\n")
        schedules = BusSchedule.objects.filter(bus=b, departure_time__date__gte=today)
        f.write(f"  Future Schedules (>= today): {schedules.count()}\n")
        if schedules.count() > 0:
             f.write(f"  Next: {schedules.first().departure_time}\n")
        f.write("\n")
