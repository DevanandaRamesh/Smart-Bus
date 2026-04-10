#!/usr/bin/env python
import os
import sys
import django
import pandas as pd
from datetime import datetime, timedelta
from decimal import Decimal

# Setup Django
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bus_ticket_ai.settings')
django.setup()

from core.models import BusAgency, Route, Bus, BusSchedule

def import_bus_dataset():
    """Import bus data from the existing dataset"""
    
    print("Importing bus data from dataset...")
    
    # Read the dataset
    dataset_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'datasets', 'indian_bus_fare_dataset.csv')
    
    try:
        df = pd.read_csv(dataset_path)
        print(f"Loaded dataset with {len(df)} records")
    except Exception as e:
        print(f"Error loading dataset: {e}")
        return
    
    # Create unique agencies from dataset
    agencies_data = df['Agency'].unique()
    agency_map = {}
    
    for agency_name in agencies_data:
        if pd.notna(agency_name):
            agency, created = BusAgency.objects.get_or_create(
                name=agency_name.strip(),
                defaults={
                    'rating': 4.0,  # Default rating
                    'contact_phone': '1800-123-4567',
                    'contact_email': f'info@{agency_name.lower().replace(" ", "")}.com',
                    'is_active': True
                }
            )
            agency_map[agency_name.strip()] = agency
            print(f"Created agency: {agency_name.strip()}")
    
    # Create unique routes from dataset
    routes_data = df[['Source', 'Destination']].drop_duplicates()
    route_map = {}
    
    for _, row in routes_data.iterrows():
        source = row['Source'].strip() if pd.notna(row['Source']) else 'Unknown'
        destination = row['Destination'].strip() if pd.notna(row['Destination']) else 'Unknown'
        
        route_key = f"{source}-{destination}"
        if route_key not in route_map:
            # Estimate distance based on common Indian routes (rough estimates)
            distance_estimates = {
                'Kolkata-Delhi': 1450, 'Delhi-Kolkata': 1450,
                'Delhi-Chennai': 2200, 'Chennai-Delhi': 2200,
                'Hyderabad-Jaipur': 1200, 'Jaipur-Hyderabad': 1200,
                'Ahmedabad-Delhi': 900, 'Delhi-Ahmedabad': 900,
                'Jaipur-Pune': 1100, 'Pune-Jaipur': 1100,
                'Chennai-Mumbai': 1300, 'Mumbai-Chennai': 1300,
                'Bangalore-Pune': 600, 'Pune-Bangalore': 600,
                'Mumbai-Pune': 150, 'Pune-Mumbai': 150,
                'Bangalore-Chennai': 350, 'Chennai-Bangalore': 350,
                'Lucknow-Delhi': 500, 'Delhi-Lucknow': 500,
            }
            
            distance = distance_estimates.get(route_key, 500)  # Default 500km
            
            route, created = Route.objects.get_or_create(
                source=source,
                destination=destination,
                defaults={
                    'distance_km': distance,
                    'estimated_duration_hours': distance / 60,  # Rough estimate
                    'base_fare': Decimal(str(distance * 2.0)),  # Base fare estimate
                    'is_active': True
                }
            )
            route_map[route_key] = route
            print(f"Created route: {source} to {destination}")
    
    # Create buses and schedules from dataset
    bus_counter = 0
    schedule_counter = 0
    
    for _, row in df.iterrows():
        try:
            # Get agency
            agency_name = row['Agency'].strip() if pd.notna(row['Agency']) else 'Unknown'
            agency = agency_map.get(agency_name)
            
            if not agency:
                continue
            
            # Get route
            source = row['Source'].strip() if pd.notna(row['Source']) else 'Unknown'
            destination = row['Destination'].strip() if pd.notna(row['Destination']) else 'Unknown'
            route_key = f"{source}-{destination}"
            route = route_map.get(route_key)
            
            if not route:
                continue
            
            # Parse bus type
            bus_type = row['Bus Type'].strip() if pd.notna(row['Bus Type']) else 'AC Seater'
            
            # Parse other fields
            total_seats = int(row['Total Seats']) if pd.notna(row['Total Seats']) else 40
            duration_hours = float(row['Duration (hours)']) if pd.notna(row['Duration (hours)']) else 8.0
            fare_price = Decimal(str(row['Fare Price (INR)'])) if pd.notna(row['Fare Price (INR)']) else Decimal('1000')
            
            # Parse travel date
            travel_date_str = row['Travel Date'].strip() if pd.notna(row['Travel Date']) else '2024-01-01'
            
            # Try different date formats
            for date_format in ['%Y-%m-%d', '%d-%m-%Y', '%Y-%d-%m']:
                try:
                    travel_date = datetime.strptime(travel_date_str, date_format).date()
                    break
                except ValueError:
                    continue
            else:
                travel_date = datetime.now().date()
            
            # Create bus
            bus_number = f"{agency_name[:3].upper()}-{1000 + bus_counter}"
            
            # Determine amenities based on bus type
            amenities = []
            if 'AC' in bus_type.upper():
                amenities.extend(['WiFi', 'Charging Point', 'Water Bottle'])
            if 'Sleeper' in bus_type.upper():
                amenities.extend(['Blanket', 'GPS Tracking'])
            if 'Volvo' in bus_type.upper() or 'Luxury' in bus_type.upper():
                amenities.extend(['Entertainment', 'GPS Tracking', 'Charging Point'])
            
            bus, created = Bus.objects.get_or_create(
                bus_number=bus_number,
                defaults={
                    'agency': agency,
                    'route': route,
                    'bus_type': bus_type.replace(' ', '_'),
                    'total_seats': total_seats,
                    'amenities': amenities,
                    'comfort_level': 2 if 'AC' in bus_type.upper() else 1,
                    'is_active': True
                }
            )
            
            # Create multiple schedules for this bus (next 30 days from travel date)
            for day_offset in range(30):
                schedule_date = travel_date + timedelta(days=day_offset)
                
                # Create 2-3 schedules per day
                for hour in [6, 14, 20]:  # 6 AM, 2 PM, 8 PM
                    departure_time = datetime.combine(schedule_date, datetime.min.time().replace(hour=hour))
                    arrival_time = departure_time + timedelta(hours=duration_hours)
                    
                    # Vary available seats (60-90% available)
                    import random
                    available_seats = int(total_seats * (0.6 + random.random() * 0.3))
                    
                    # Adjust price based on demand (weekend higher, weekday lower)
                    price_multiplier = 1.0
                    if schedule_date.weekday() >= 5:  # Weekend
                        price_multiplier = 1.2
                    elif day_offset < 7:  # Near future
                        price_multiplier = 1.1
                    
                    final_price = fare_price * Decimal(str(price_multiplier))
                    
                    BusSchedule.objects.get_or_create(
                        bus=bus,
                        departure_time=departure_time,
                        arrival_time=arrival_time,
                        defaults={
                            'available_seats': available_seats,
                            'base_price': final_price,
                            'is_active': True
                        }
                    )
                    schedule_counter += 1
            
            bus_counter += 1
            
            if bus_counter % 100 == 0:
                print(f"Processed {bus_counter} buses, {schedule_counter} schedules...")
                
        except Exception as e:
            print(f"Error processing row: {e}")
            continue
    
    print(f"Import completed!")
    print(f"Created {len(agency_map)} agencies")
    print(f"Created {len(route_map)} routes")
    print(f"Created {bus_counter} buses")
    print(f"Created {schedule_counter} schedules")

if __name__ == "__main__":
    import_bus_dataset()
