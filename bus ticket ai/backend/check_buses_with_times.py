import os
import django
import sys

# Set up Django environment
sys.path.append(r'C:\Users\ADMIN\Downloads\bus  ai\bus ticket ai\backend')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bus_ticket_ai.settings')
django.setup()

from core.models import Bus, Route, BusSchedule

buses_with_valid_routes = Bus.objects.filter(route__departure_time__isnull=False)
print(f"Buses with valid routes (having departure time): {buses_with_valid_routes.count()}")
for b in buses_with_valid_routes:
    print(f"Bus: {b.bus_number}, Route: {b.route}")
    schedules = BusSchedule.objects.filter(bus=b)
    print(f"  Schedule Count: {schedules.count()}")
