import os
import django
import sys

# Set up Django environment
sys.path.append(r'C:\Users\ADMIN\Downloads\bus  ai\bus ticket ai\backend')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bus_ticket_ai.settings')
django.setup()

from core.models import Bus, Route, BusSchedule

with open(r'C:\Users\ADMIN\Downloads\bus  ai\bus ticket ai\backend\bus_route_check.txt', 'w') as f:
    f.write("--- Buses and their Routes ---\n")
    buses = Bus.objects.all()
    for b in buses:
        f.write(f"Bus: {b.bus_number}, Route: {b.route.source} to {b.route.destination}, Dept: {b.route.departure_time}, Arr: {b.route.arrival_time}\n")
