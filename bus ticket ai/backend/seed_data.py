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

def create_sample_data():
    """Create sample bus data for testing"""
    
    print("Creating sample bus data...")
    
    # Create bus agencies
    agencies = [
        BusAgency.objects.create(
            name="SmartBus Express",
            rating=4.5,
            contact_phone="1800-123-4567",
            contact_email="info@smartbus.ai",
            is_active=True
        ),
        BusAgency.objects.create(
            name="Royal Travels",
            rating=4.2,
            contact_phone="1800-987-6543",
            contact_email="info@royaltravels.com",
            is_active=True
        ),
        BusAgency.objects.create(
            name="Comfort Lines",
            rating=4.0,
            contact_phone="1800-555-1234",
            contact_email="info@comfortlines.com",
            is_active=True
        ),
    ]
    
    # Create routes
    routes_data = [
        ("nagpur", "kochi", 1200),
        ("kochi", "nagpur", 1200),
        ("mumbai", "delhi", 1400),
        ("delhi", "mumbai", 1400),
        ("bangalore", "chennai", 350),
        ("chennai", "bangalore", 350),
        ("hyderabad", "pune", 500),
        ("pune", "hyderabad", 500),
        ("jaipur", "ahmedabad", 600),
        ("ahmedabad", "jaipur", 600),
    ]
    
    routes = []
    for source, destination, distance in routes_data:
        route = Route.objects.create(
            source=source.title(),
            destination=destination.title(),
            distance_km=distance,
            estimated_duration_hours=distance/60,  # Rough estimate
            is_active=True
        )
        routes.append(route)
    
    # Create buses
    bus_types = ["AC_Seater", "AC_Sleeper", "Non_AC_Seater", "Volvo_Multi_Axle"]
    amenities_options = [
        ["WiFi", "Charging Point", "Water Bottle", "GPS Tracking"],
        ["WiFi", "Blanket", "Water Bottle", "GPS Tracking"],
        ["Charging Point", "GPS Tracking"],
        ["WiFi", "Charging Point", "Blanket", "Water Bottle", "GPS Tracking", "Entertainment"],
    ]
    
    buses = []
    for i in range(20):  # Create 20 buses
        agency = agencies[i % len(agencies)]
        route = routes[i % len(routes)]
        bus_type = bus_types[i % len(bus_types)]
        amenities = amenities_options[i % len(amenities_options)]
        
        bus = Bus.objects.create(
            agency=agency,
            route=route,
            bus_number=f"SB-{1000 + i}",
            bus_type=bus_type,
            total_seats=40 if "Seater" in bus_type else 30,
            amenities=amenities,
            comfort_level=2 if "AC" in bus_type else 1,
            is_active=True
        )
        buses.append(bus)
    
    # Create bus schedules for next 30 days
    for bus in buses:
        for day_offset in range(30):
            departure_date = datetime.now().date() + timedelta(days=day_offset)
            
            # Create 2-3 schedules per day per bus
            for schedule_time in [6, 14, 20]:  # 6 AM, 2 PM, 8 PM
                departure_time = datetime.combine(
                    departure_date, 
                    datetime.min.time().replace(hour=schedule_time)
                )
                arrival_time = departure_time + timedelta(
                    hours=int(bus.route.estimated_duration_hours)
                )
                
                # Random available seats (70-95% available)
                available_seats = int(bus.total_seats * (0.7 + (day_offset % 3) * 0.1))
                
                # Random base price based on distance and bus type
                base_price = Decimal(str(
                    bus.route.distance_km * (2.5 if "AC" in bus.bus_type else 1.8)
                ))
                
                BusSchedule.objects.create(
                    bus=bus,
                    departure_time=departure_time,
                    arrival_time=arrival_time,
                    available_seats=available_seats,
                    base_price=base_price,
                    is_active=True
                )
    
    print(f"Created {len(agencies)} agencies")
    print(f"Created {len(routes)} routes")
    print(f"Created {len(buses)} buses")
    print(f"Created schedules for next 30 days")
    print("Sample data creation completed!")

if __name__ == "__main__":
    create_sample_data()
