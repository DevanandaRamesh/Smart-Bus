#!/usr/bin/env python
import os
import sys
import django
from datetime import datetime, timedelta
from decimal import Decimal

# Setup Django
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bus_ticket_ai.settings')
django.setup()

from core.models import BusAgency, Route, Bus, BusSchedule

def quick_seed():
    """Quick seed with sample data"""
    
    print("Quick seeding database...")
    
    # Create agencies
    agencies = [
        ("RedBus", "redbus@support.com", "1800-123-4567"),
        ("VRL Travels", "info@vrltravels.com", "1800-987-6543"),
        ("Parveen Travels", "info@parveentravels.com", "1800-555-1234"),
    ]
    
    for name, email, phone in agencies:
        agency, created = BusAgency.objects.get_or_create(
            name=name,
            defaults={
                'contact_email': email,
                'contact_phone': phone,
                'address': f'{name} Office, Bangalore',
                'rating': 4.2,
                'is_active': True
            }
        )
        print(f"Agency {name}: {'Created' if created else 'Exists'}")
    
    # Create routes
    routes = [
        ("Lucknow", "Delhi", 500, 8.0),
        ("Delhi", "Lucknow", 500, 8.0),
        ("Bangalore", "Pune", 600, 10.0),
        ("Pune", "Bangalore", 600, 10.0),
        ("Mumbai", "Hyderabad", 700, 12.0),
        ("Hyderabad", "Mumbai", 700, 12.0),
        ("Kolkata", "Chennai", 1600, 24.0),
        ("Chennai", "Kolkata", 1600, 24.0),
    ]
    
    for source, dest, distance, duration in routes:
        route, created = Route.objects.get_or_create(
            source=source,
            destination=dest,
            defaults={
                'distance_km': distance,
                'estimated_duration_hours': duration,
                'base_fare': Decimal(str(distance * 2.5)),
                'is_active': True
            }
        )
        print(f"Route {source}->{dest}: {'Created' if created else 'Exists'}")
    
    # Create buses
    agencies_list = list(BusAgency.objects.all())
    routes_list = list(Route.objects.all())
    
    bus_types = ["AC_Seater", "Non_AC_Seater", "AC_Sleeper", "Volvo_Multi_Axle"]
    
    for i, route in enumerate(routes_list):
        agency = agencies_list[i % len(agencies_list)]
        bus_type = bus_types[i % len(bus_types)]
        
        bus, created = Bus.objects.get_or_create(
            bus_number=f"{agency.name[:3].upper()}-{1000 + i}",
            defaults={
                'agency': agency,
                'route': route,
                'bus_type': bus_type,
                'total_seats': 40 if 'Seater' in bus_type else 30,
                'amenities': ['WiFi', 'Charging Point', 'Water Bottle'],
                'comfort_level': 2 if 'AC' in bus_type else 1,
                'is_active': True
            }
        )
        print(f"Bus {bus.bus_number}: {'Created' if created else 'Exists'}")
        
        # Create schedules for next 30 days
        for day_offset in range(30):
            departure_date = datetime.now().date() + timedelta(days=day_offset)
            
            # 3 schedules per day
            for hour in [6, 14, 22]:
                departure_time = datetime.combine(
                    departure_date, 
                    datetime.min.time().replace(hour=hour)
                )
                arrival_time = departure_time + timedelta(hours=float(route.estimated_duration_hours))
                
                schedule, created = BusSchedule.objects.get_or_create(
                    bus=bus,
                    departure_time=departure_time,
                    defaults={
                        'arrival_time': arrival_time,
                        'available_seats': bus.total_seats - 5,  # 5 seats booked
                        'base_price': Decimal(str(float(route.distance_km) * 2.5)),
                        'is_active': True
                    }
                )
    
    print("Quick seeding completed!")
    print(f"Created {len(agencies_list)} agencies")
    print(f"Created {len(routes_list)} routes")
    print(f"Created {Bus.objects.count()} buses")
    print(f"Created {BusSchedule.objects.count()} schedules")

if __name__ == "__main__":
    quick_seed()
