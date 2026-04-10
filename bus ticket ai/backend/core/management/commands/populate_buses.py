from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta, date
from core.models import BusAgency, Route, Bus, BusSchedule
from random import randint, choice

class Command(BaseCommand):
    help = 'Populates the database with initial bus data'

    def handle(self, *args, **kwargs):
        self.stdout.write(self.style.SUCCESS('Starting data population...'))

        # Create Bus Agencies
        agencies = [
            {'name': 'SmartBus Travels', 'email': 'smartbus@example.com', 'rating': 4.5},
            {'name': 'SRS Travels', 'email': 'srs@example.com', 'rating': 4.2},
            {'name': 'VRL Logistics', 'email': 'vrl@example.com', 'rating': 4.0},
            {'name': 'Orange Tours', 'email': 'orange@example.com', 'rating': 4.3},
            {'name': 'KPN Travels', 'email': 'kpn@example.com', 'rating': 3.8},
        ]

        created_agencies = []
        for agency_data in agencies:
            agency, created = BusAgency.objects.get_or_create(
                name=agency_data['name'],
                defaults={
                    'contact_email': agency_data['email'],
                    'contact_phone': '9876543210',
                    'address': 'Bangalore',
                    'rating': agency_data['rating']
                }
            )
            created_agencies.append(agency)
            if created:
                self.stdout.write(f"Created agency: {agency.name}")

        # Create Routes
        routes_data = [
            {'source': 'Chennai', 'destination': 'Bangalore', 'distance': 350, 'duration': 6.5, 'base_fare': 600},
            {'source': 'Bangalore', 'destination': 'Chennai', 'distance': 350, 'duration': 6.5, 'base_fare': 600},
            {'source': 'Hyderabad', 'destination': 'Bangalore', 'distance': 570, 'duration': 9.0, 'base_fare': 800},
            {'source': 'Bangalore', 'destination': 'Hyderabad', 'distance': 570, 'duration': 9.0, 'base_fare': 800},
            {'source': 'Mumbai', 'destination': 'Pune', 'distance': 150, 'duration': 3.0, 'base_fare': 300},
            {'source': 'Pune', 'destination': 'Mumbai', 'distance': 150, 'duration': 3.0, 'base_fare': 300},
        ]

        created_routes = []
        for route_data in routes_data:
            route, created = Route.objects.get_or_create(
                source=route_data['source'],
                destination=route_data['destination'],
                defaults={
                    'distance_km': route_data['distance'],
                    'estimated_duration_hours': route_data['duration'],
                    'base_fare': route_data['base_fare']
                }
            )
            created_routes.append(route)
            if created:
                self.stdout.write(f"Created route: {route}")

        # Create Buses
        bus_types = [
            ('ac_sleeper', 'AC Sleeper', 30),
            ('non_ac_seater', 'Non-AC Seater', 50),
            ('ac_seater', 'AC Seater', 45),
            ('volvo', 'Volvo', 40),
            ('luxury', 'Luxury', 36)
        ]

        created_buses = []
        for i in range(20):  # Create 20 random buses
            agency = choice(created_agencies)
            route = choice(created_routes)
            bus_type_code, bus_type_label, seats = choice(bus_types)
            
            bus, created = Bus.objects.get_or_create(
                bus_number=f"{agency.name[:3].upper()}-{randint(1000, 9999)}",
                defaults={
                    'agency': agency,
                    'route': route,
                    'bus_type': bus_type_code,
                    'total_seats': seats,
                    'comfort_level': randint(3, 5),
                    'amenities': ['wifi', 'charging', 'water', 'blanket']
                }
            )
            created_buses.append(bus)
            if created:
                self.stdout.write(f"Created bus: {bus}")

        # Create Schedules for next 30 days
        today = timezone.now().date()
        
        # Populate for specific requested date first
        target_date = date(2026, 3, 20)
        dates_to_populate = [today + timedelta(days=i) for i in range(7)]
        dates_to_populate.append(target_date)

        for travel_date in dates_to_populate:
            for bus in created_buses:
                # Random departure time between 6 AM and 10 PM
                hour = randint(6, 22)
                minute = choice([0, 15, 30, 45])
                
                departure_time = timezone.make_aware(
                    timezone.datetime.combine(travel_date, timezone.datetime.min.time()) + timedelta(hours=hour, minutes=minute)
                )
                
                arrival_time = departure_time + timedelta(hours=float(bus.route.estimated_duration_hours))
                
                # Vary base price slightly
                price_variation = randint(-50, 100)
                final_base_price = float(bus.route.base_fare) + price_variation
                
                # Check if schedule exists
                schedule, created = BusSchedule.objects.get_or_create(
                    bus=bus,
                    departure_time=departure_time,
                    defaults={
                        'arrival_time': arrival_time,
                        'available_seats': randint(5, bus.total_seats),
                        'base_price': final_base_price,
                        'is_active': True
                    }
                )
                
                if created:
                    self.stdout.write(f"Created schedule for {bus} on {travel_date}")

        self.stdout.write(self.style.SUCCESS('Data population complete!'))
