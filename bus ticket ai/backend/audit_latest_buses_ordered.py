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
with open(r'C:\Users\ADMIN\Downloads\bus  ai\bus ticket ai\backend\bus_audit_report_ordered.txt', 'w') as f:
    f.write("Latest 20 Buses Added (Ordered Schedules):\n")
    for b in new_buses:
        f.write(f"Number: {b.bus_number}, Route: {b.route}\n")
        f.write(f"  Route Dept: {b.route.departure_time}\n")
        schedules = BusSchedule.objects.filter(bus=b, departure_time__date__gte=today).order_by('departure_time')
        f.write(f"  Future Schedules: {schedules.count()}\n")
        if schedules.count() > 0:
             f.write(f"  Next 3: {[str(s.departure_time) for s in schedules[:3]]}\n")
        f.write("\n")
