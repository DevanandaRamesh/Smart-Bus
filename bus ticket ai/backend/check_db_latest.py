import os
import django
import sys

# Set up Django environment
sys.path.append(r'C:\Users\ADMIN\Downloads\bus  ai\bus ticket ai\backend')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bus_ticket_ai.settings')
django.setup()

from core.models import Bus, Route, BusSchedule, BusAgency

def check_data():
    print("--- 5 Latest Routes ---")
    routes = Route.objects.all().order_by('-created_at')[:5]
    for r in routes:
        print(f"ID: {r.id}, Source: {r.source}, Dest: {r.destination}, Dept: {r.departure_time}, Arr: {r.arrival_time}, Dur: {r.duration}, Active: {r.is_active}")
    
    print("\n--- 5 Latest Buses ---")
    buses = Bus.objects.all().order_by('-created_at')[:5]
    for b in buses:
        print(f"ID: {b.id}, Number: {b.bus_number}, Route: {b.route.source} to {b.route.destination}, Seats: {b.total_seats}, Active: {b.is_active}")
    
    print("\n--- 5 Latest Schedules ---")
    schedules = BusSchedule.objects.all().order_by('-created_at')[:5]
    for s in schedules:
        print(f"Bus: {s.bus.bus_number}, Dept: {s.departure_time}, Arr: {s.arrival_time}, Avail: {s.available_seats}")

if __name__ == "__main__":
    check_data()
