import os
import django
import sys

# Set up Django environment
sys.path.append(r'C:\Users\ADMIN\Downloads\bus  ai\bus ticket ai\backend')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bus_ticket_ai.settings')
django.setup()

from core.models import Bus, Route, BusSchedule
from datetime import time

route_id = '88cc9e43-2296-4c1e-a618-45555248eed7'
route = Route.objects.get(id=route_id)
route.departure_time = time(8, 0)
route.duration = 24.0 # Bangalore to Kolkata is long
route.save()
print(f"Updated route {route_id} with departure time 08:00")

# Now try to sync for a bus on this route
bus = Bus.objects.filter(route=route).first()
if bus:
    print(f"Syncing bus {bus.bus_number}")
    from api.views import _sync_bus_search_schedules
    count = _sync_bus_search_schedules(bus)
    print(f"Schedules created: {count}")
else:
    print("No bus found for this route")
