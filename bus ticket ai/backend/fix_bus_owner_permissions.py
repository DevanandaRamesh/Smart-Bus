#!/usr/bin/env python
"""
Normalize bus owner permissions so only real admins retain Django staff access.
"""

import os
import sys
import django

# Add the backend directory to the Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bus_ticket_ai.settings')
django.setup()

from core.models import User

def fix_bus_owner_permissions():
    """Remove accidental staff access from users with role='bus_owner'."""
    
    # Get all bus owners
    bus_owners = User.objects.filter(role='bus_owner')
    
    print(f"Found {bus_owners.count()} bus owners")
    
    updated_count = 0
    for bus_owner in bus_owners:
        if bus_owner.is_staff:
            bus_owner.is_staff = False
            bus_owner.save()
            updated_count += 1
            print(f"Updated {bus_owner.email} - set is_staff=False")
        else:
            print(f"{bus_owner.email} - already has is_staff=False")
    
    print(f"\nUpdated {updated_count} bus owners with is_staff=False")
    print("Bus owner permissions have been normalized.")

if __name__ == '__main__':
    fix_bus_owner_permissions()
