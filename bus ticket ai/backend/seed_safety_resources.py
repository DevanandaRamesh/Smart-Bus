import os
import sys
import django

# Add the backend directory to Python path
sys.path.append(os.path.join(os.path.dirname(__file__), 'backend'))

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bus_ticket_ai.settings')
django.setup()

from core.models import WomenSafetyResource

def seed_safety_resources():
    """Seed women's safety resources"""
    
    resources = [
        {
            'resource_type': 'helpline',
            'name': 'National Women Helpline',
            'description': '24/7 helpline for women in distress. Provides counseling, legal aid, and emergency support.',
            'contact_number': '1091',
            'email': 'womenhelpline@gov.in',
            'website': 'https://www.womenhelpline.in',
            'address': 'Ministry of Women and Child Development, New Delhi',
            'is_24_7': True,
            'priority': 10,
        },
        {
            'resource_type': 'police',
            'name': 'Police Emergency',
            'description': 'Emergency police services for immediate assistance in any threatening situation.',
            'contact_number': '100',
            'is_24_7': True,
            'priority': 9,
        },
        {
            'resource_type': 'hospital',
            'name': 'Ambulance Services',
            'description': 'Emergency medical services for immediate medical assistance.',
            'contact_number': '108',
            'is_24_7': True,
            'priority': 8,
        },
        {
            'resource_type': 'helpline',
            'name': 'Railway Security Helpline',
            'description': 'Security helpline for women traveling by trains and at railway stations.',
            'contact_number': '182',
            'is_24_7': True,
            'priority': 7,
        },
        {
            'resource_type': 'ngo',
            'name': 'Sakhi Women\'s Helpline',
            'description': 'NGO providing support services for women facing violence and harassment.',
            'contact_number': '1800-233-3333',
            'email': 'info@sakhi.org',
            'website': 'https://www.sakhi.org',
            'address': 'Multiple locations across India',
            'is_24_7': False,
            'priority': 6,
        },
        {
            'resource_type': 'legal_aid',
            'name': 'National Legal Services Authority',
            'description': 'Free legal aid and services for women in need of legal assistance.',
            'contact_number': '15100',
            'email': 'nalsa@gov.in',
            'website': 'https://nalsa.gov.in',
            'address': 'Supreme Court of India, New Delhi',
            'is_24_7': False,
            'priority': 5,
        },
        {
            'resource_type': 'counseling',
            'name': 'Mental Health Helpline',
            'description': '24/7 mental health support and counseling services.',
            'contact_number': '1800-599-0019',
            'email': 'help@mentalhealth.org',
            'website': 'https://www.mentalhealth.org',
            'is_24_7': True,
            'priority': 4,
        },
        {
            'resource_type': 'helpline',
            'name': 'Childline India',
            'description': 'Helpline for children and young women in need of care and protection.',
            'contact_number': '1098',
            'email': 'childline1098@gmail.com',
            'website': 'https://www.childlineindia.org',
            'is_24_7': True,
            'priority': 3,
        },
        {
            'resource_type': 'ngo',
            'name': 'Women\'s Rights Initiative',
            'description': 'NGO working towards women\'s safety and empowerment.',
            'contact_number': '080-25452545',
            'email': 'contact@womensrights.org',
            'website': 'https://www.womensrights.org',
            'address': 'Bangalore, Karnataka',
            'is_24_7': False,
            'priority': 2,
        },
        {
            'resource_type': 'police',
            'name': 'Women\'s Police Helpline',
            'description': 'Special helpline staffed by women police officers for women\'s safety concerns.',
            'contact_number': '1090',
            'is_24_7': True,
            'priority': 1,
        },
    ]
    
    print("Seeding women's safety resources...")
    
    for resource_data in resources:
        resource, created = WomenSafetyResource.objects.get_or_create(
            name=resource_data['name'],
            defaults=resource_data
        )
        
        if created:
            print(f"Created: {resource.name}")
        else:
            print(f"Already exists: {resource.name}")
    
    print(f"\nTotal safety resources: {WomenSafetyResource.objects.count()}")

if __name__ == '__main__':
    seed_safety_resources()
