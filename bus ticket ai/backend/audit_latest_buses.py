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
new_buses = Bus.objects.all().order_by('-created_at')[:10]
print(f"Latest 10 Buses Added:")
for b in new_buses:
    print(f"Number: {b.bus_number}, Route: {b.route}, Created: {b.created_at}")
    print(f"  Route Dept: {b.route.departure_time}, Route Freq: {b.route.frequency}")
    schedules = BusSchedule.objects.filter(bus=b, departure_time__date__gte=today)
    print(f"  Future Schedules: {schedules.count()}")
