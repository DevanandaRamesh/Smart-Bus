import os
import django
import sys

# Set up Django environment
sys.path.append(r'C:\Users\ADMIN\Downloads\bus  ai\bus ticket ai\backend')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bus_ticket_ai.settings')
django.setup()

from core.models import Bus, Route, BusSchedule

route_id = 'fc156319-d293-4940-a34f-703d0786b473'
buses = Bus.objects.filter(route_id=route_id)
print(f"Buses for route {route_id}: {buses.count()}")
for b in buses:
    print(f"Bus: {b.bus_number}")
    schedules = BusSchedule.objects.filter(bus=b)
    print(f"  Schedules: {schedules.count()}")
