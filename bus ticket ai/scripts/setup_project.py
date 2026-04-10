#!/usr/bin/env python
"""
Django management script for Bus Ticket AI project
"""

import os
import sys
import django
from django.core.management import execute_from_command_line
from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import User, BusAgency, Route, Bus, BusSchedule
from datetime import datetime, timedelta
import random

# Add the project directory to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Set up Django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "bus_ticket_ai.settings")
django.setup()


class Command(BaseCommand):
    help = "Setup initial data for Bus Ticket AI project"

    def handle(self, *args, **options):
        self.stdout.write("Setting up initial data for Bus Ticket AI...")

        try:
            with transaction.atomic():
                # Create bus agencies
                self.create_bus_agencies()

                # Create routes
                self.create_routes()

                # Create buses
                self.create_buses()

                # Create schedules
                self.create_schedules()

                # Create admin user
                self.create_admin_user()

            self.stdout.write(
                self.style.SUCCESS("Initial data setup completed successfully!")
            )

        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"Error setting up initial data: {str(e)}")
            )

    def create_bus_agencies(self):
        """Create sample bus agencies"""
        agencies_data = [
            {
                "name": "Express Travels",
                "contact_email": "info@expresstravels.com",
                "contact_phone": "+91-9876543210",
                "address": "123 Main Street, Mumbai, Maharashtra 400001",
                "rating": 4.5,
            },
            {
                "name": "SuperBus Lines",
                "contact_email": "contact@superbus.com",
                "contact_phone": "+91-9876543211",
                "address": "456 Park Road, Delhi, Delhi 110001",
                "rating": 4.2,
            },
            {
                "name": "Royal Cruiser",
                "contact_email": "info@royalcruiser.com",
                "contact_phone": "+91-9876543212",
                "address": "789 Highway, Bangalore, Karnataka 560001",
                "rating": 4.7,
            },
            {
                "name": "Comfort Ride",
                "contact_email": "support@comfortride.com",
                "contact_phone": "+91-9876543213",
                "address": "321 Station Road, Chennai, Tamil Nadu 600001",
                "rating": 4.0,
            },
        ]

        for agency_data in agencies_data:
            agency, created = BusAgency.objects.get_or_create(
                name=agency_data["name"], defaults=agency_data
            )
            if created:
                self.stdout.write(f"Created agency: {agency.name}")

    def create_routes(self):
        """Create sample routes"""
        routes_data = [
            {
                "source": "Mumbai",
                "destination": "Delhi",
                "distance_km": 1440,
                "estimated_duration_hours": 18,
                "base_fare": 2500,
            },
            {
                "source": "Delhi",
                "destination": "Mumbai",
                "distance_km": 1440,
                "estimated_duration_hours": 18,
                "base_fare": 2500,
            },
            {
                "source": "Bangalore",
                "destination": "Chennai",
                "distance_km": 350,
                "estimated_duration_hours": 6,
                "base_fare": 800,
            },
            {
                "source": "Chennai",
                "destination": "Bangalore",
                "distance_km": 350,
                "estimated_duration_hours": 6,
                "base_fare": 800,
            },
            {
                "source": "Kolkata",
                "destination": "Mumbai",
                "distance_km": 1950,
                "estimated_duration_hours": 24,
                "base_fare": 3200,
            },
            {
                "source": "Mumbai",
                "destination": "Kolkata",
                "distance_km": 1950,
                "estimated_duration_hours": 24,
                "base_fare": 3200,
            },
            {
                "source": "Pune",
                "destination": "Hyderabad",
                "distance_km": 560,
                "estimated_duration_hours": 8,
                "base_fare": 1200,
            },
            {
                "source": "Hyderabad",
                "destination": "Pune",
                "distance_km": 560,
                "estimated_duration_hours": 8,
                "base_fare": 1200,
            },
            {
                "source": "Jaipur",
                "destination": "Delhi",
                "distance_km": 280,
                "estimated_duration_hours": 4,
                "base_fare": 600,
            },
            {
                "source": "Delhi",
                "destination": "Jaipur",
                "distance_km": 280,
                "estimated_duration_hours": 4,
                "base_fare": 600,
            },
        ]

        for route_data in routes_data:
            route, created = Route.objects.get_or_create(
                source=route_data["source"],
                destination=route_data["destination"],
                defaults=route_data,
            )
            if created:
                self.stdout.write(
                    f"Created route: {route.source} to {route.destination}"
                )

    def create_buses(self):
        """Create sample buses"""
        bus_types = [
            "AC Seater",
            "AC Sleeper",
            "Non-AC Seater",
            "Non-AC Sleeper",
            "Volvo",
            "Luxury",
        ]
        agencies = BusAgency.objects.all()
        routes = Route.objects.all()

        for agency in agencies:
            for route in routes[:3]:  # Create 3 buses per agency per route
                bus_type = random.choice(bus_types)
                total_seats = random.choice([35, 40, 45, 50])
                comfort_level = random.randint(1, 5)
                amenities = self.generate_amenities(bus_type)

                bus_number = f"{agency.name[:3].upper()}-{random.randint(1000, 9999)}"

                bus, created = Bus.objects.get_or_create(
                    bus_number=bus_number,
                    defaults={
                        "agency": agency,
                        "route": route,
                        "bus_type": bus_type,
                        "total_seats": total_seats,
                        "comfort_level": comfort_level,
                        "amenities": amenities,
                    },
                )
                if created:
                    self.stdout.write(f"Created bus: {bus.bus_number} ({bus_type})")

    def generate_amenities(self, bus_type):
        """Generate amenities based on bus type"""
        base_amenities = ["WiFi", "Charging Points", "Water Bottle"]

        if "AC" in bus_type:
            base_amenities.append("Air Conditioning")

        if "Sleeper" in bus_type:
            base_amenities.extend(["Blanket", "Pillow"])

        if bus_type in ["Volvo", "Luxury"]:
            base_amenities.extend(["Entertainment System", "Snacks", "Reading Light"])

        return base_amenities

    def create_schedules(self):
        """Create sample bus schedules"""
        buses = Bus.objects.all()

        for bus in buses:
            # Create schedules for next 30 days
            for days_ahead in range(30):
                departure_date = datetime.now() + timedelta(days=days_ahead)

                # Random departure time between 6 AM and 10 PM
                departure_hour = random.randint(6, 22)
                departure_minute = random.choice([0, 15, 30, 45])

                departure_time = departure_date.replace(
                    hour=departure_hour,
                    minute=departure_minute,
                    second=0,
                    microsecond=0,
                )

                # Calculate arrival time
                duration_hours = bus.route.estimated_duration_hours
                arrival_time = departure_time + timedelta(hours=duration_hours)

                # Random base price variation
                price_variation = random.uniform(0.9, 1.1)
                base_price = bus.route.base_fare * price_variation

                # Random available seats
                available_seats = random.randint(
                    int(bus.total_seats * 0.3), bus.total_seats
                )

                schedule, created = BusSchedule.objects.get_or_create(
                    bus=bus,
                    departure_time=departure_time,
                    defaults={
                        "arrival_time": arrival_time,
                        "available_seats": available_seats,
                        "base_price": round(base_price, 2),
                    },
                )
                if created:
                    self.stdout.write(
                        f"Created schedule for {bus.bus_number} on {departure_time.date()}"
                    )

    def create_admin_user(self):
        """Create admin user"""
        admin_data = {
            "email": "admin@busticketai.com",
            "username": "admin",
            "first_name": "System",
            "last_name": "Administrator",
            "is_staff": True,
            "is_superuser": True,
            "membership_type": "platinum",
            "loyalty_points": 10000,
        }

        admin, created = User.objects.get_or_create(
            email=admin_data["email"], defaults=admin_data
        )

        if created:
            admin.set_password("admin123")
            admin.save()
            self.stdout.write(
                "Created admin user: admin@busticketai.com (password: admin123)"
            )
        else:
            self.stdout.write("Admin user already exists")


if __name__ == "__main__":
    # Run the setup command
    from django.core.management import call_command

    call_command("setup_initial_data")
