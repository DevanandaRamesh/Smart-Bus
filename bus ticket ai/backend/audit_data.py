import os
import django
import sys

# Set up Django environment
sys.path.append(r'C:\Users\ADMIN\Downloads\bus  ai\bus ticket ai\backend')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bus_ticket_ai.settings')
django.setup()

from core.models import Bus, Route, BusSchedule, BusAgency

with open(r'C:\Users\ADMIN\Downloads\bus  ai\bus ticket ai\backend\data_check_report.txt', 'w') as f:
    f.write("--- 5 Latest Routes ---\n")
    routes = Route.objects.all().order_by('-created_at')[:5]
    for r in routes:
        f.write(f"ID: {r.id}, Source: {r.source}, Dest: {r.destination}, Dept: {r.departure_time}, Arr: {r.arrival_time}, Dur: {r.duration}, Active: {r.is_active}\n")
    
    f.write("\n--- 5 Latest Buses ---\n")
    buses = Bus.objects.all().order_by('-created_at')[:5]
    for b in buses:
        f.write(f"ID: {b.id}, Number: {b.bus_number}, Route: {b.route.source} to {b.route.destination}, Seats: {b.total_seats}, Active: {b.is_active}\n")
    
    f.write("\n--- 5 Latest Schedules ---\n")
    schedules = BusSchedule.objects.all().order_by('-created_at')[:5]
    for s in schedules:
        f.write(f"Bus: {s.bus.bus_number}, Dept: {s.departure_time}, Arr: {s.arrival_time}, Avail: {s.available_seats}\n")
    
    f.write("\n--- Today's Schedules ---\n")
    from django.utils import timezone
    today = timezone.localdate()
    schedules_today = BusSchedule.objects.filter(departure_time__date=today)
    f.write(f"Count for {today}: {schedules_today.count()}\n")
    for s in schedules_today:
         f.write(f"Bus: {s.bus.bus_number}, Route: {s.bus.route}\n")
