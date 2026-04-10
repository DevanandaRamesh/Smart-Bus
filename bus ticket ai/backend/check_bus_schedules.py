import os
import django
import sys

# Set up Django environment
sys.path.append(r'C:\Users\ADMIN\Downloads\bus  ai\bus ticket ai\backend')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bus_ticket_ai.settings')
django.setup()

from core.models import Bus, Route, BusSchedule
from django.utils import timezone

bus_number = 'KL-23- 007 -B3'
bus = Bus.objects.get(bus_number=bus_number)
schedules = BusSchedule.objects.filter(bus=bus)
print(f"Schedules for {bus_number}: {schedules.count()}")
for s in schedules:
    print(f"  {s.departure_time}")
