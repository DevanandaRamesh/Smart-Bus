from django.shortcuts import render, get_object_or_404
from rest_framework import status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.pagination import PageNumberPagination
from django.db.models import Q
from django.utils import timezone
from datetime import timedelta
import logging

from core.models import (
    User, WomenSafetyAlert, WomenSafetyResource, Booking
)

logger = logging.getLogger(__name__)


class IsWomenOnly(permissions.BasePermission):
    """
    Custom permission to only allow women users to access the resource.
    """
    def has_permission(self, request, view):
        return (
            request.user and 
            request.user.is_authenticated and 
            request.user.gender == 'female'
        )


def women_safety_view(request):
    """Serve the women's safety page"""
    return render(request, 'women_safety.html')


@api_view(['GET'])
@permission_classes([IsWomenOnly])
def women_safety_dashboard(request):
    """Women's safety dashboard with statistics"""
    try:
        user = request.user
        
        # Get user's safety alerts
        user_alerts = WomenSafetyAlert.objects.filter(user=user).order_by('-created_at')
        
        # Get active alerts count
        active_alerts_count = user_alerts.filter(status='active').count()
        
        # Get recent alerts (last 7 days)
        recent_alerts = user_alerts.filter(
            created_at__gte=timezone.now() - timedelta(days=7)
        ).count()
        
        # Get safety resources
        safety_resources = WomenSafetyResource.objects.filter(is_active=True).order_by('-priority')
        
        data = {
            'active_alerts_count': active_alerts_count,
            'recent_alerts_count': recent_alerts,
            'total_alerts_count': user_alerts.count(),
            'safety_resources_count': safety_resources.count(),
            'recent_alerts': [
                {
                    'id': str(alert.id),
                    'alert_type': alert.alert_type,
                    'severity': alert.severity,
                    'status': alert.status,
                    'description': alert.description[:100] + '...' if len(alert.description) > 100 else alert.description,
                    'created_at': alert.created_at.isoformat(),
                }
                for alert in user_alerts[:5]
            ],
            'safety_resources': [
                {
                    'id': str(resource.id),
                    'name': resource.name,
                    'resource_type': resource.resource_type,
                    'contact_number': resource.contact_number,
                    'is_24_7': resource.is_24_7,
                    'description': resource.description[:100] + '...' if len(resource.description) > 100 else resource.description,
                }
                for resource in safety_resources[:10]
            ]
        }
        
        return Response(data, status=status.HTTP_200_OK)
        
    except Exception as e:
        logger.error(f"Error in women_safety_dashboard: {str(e)}")
        return Response(
            {'error': 'Failed to load safety dashboard'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([IsWomenOnly])
def safety_alerts_list(request):
    """Get list of user's safety alerts"""
    try:
        user = request.user
        alerts = WomenSafetyAlert.objects.filter(user=user).order_by('-created_at')
        
        # Filter by status if provided
        status_filter = request.GET.get('status')
        if status_filter:
            alerts = alerts.filter(status=status_filter)
        
        # Pagination
        paginator = PageNumberPagination()
        paginator.page_size = 10
        result_page = paginator.paginate_queryset(alerts, request)
        
        data = [
            {
                'id': str(alert.id),
                'alert_type': alert.alert_type,
                'severity': alert.severity,
                'status': alert.status,
                'description': alert.description,
                'current_location': alert.current_location,
                'bus_location': alert.bus_location,
                'contact_number': alert.contact_number,
                'is_anonymous': alert.is_anonymous,
                'created_at': alert.created_at.isoformat(),
                'resolved_at': alert.resolved_at.isoformat() if alert.resolved_at else None,
            }
            for alert in result_page
        ]
        
        return paginator.get_paginated_response(data)
        
    except Exception as e:
        logger.error(f"Error in safety_alerts_list: {str(e)}")
        return Response(
            {'error': 'Failed to load safety alerts'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['POST'])
@permission_classes([IsWomenOnly])
def create_safety_alert(request):
    """Create a new safety alert"""
    try:
        user = request.user
        data = request.data
        
        # Validate required fields
        if not data.get('alert_type') or not data.get('description'):
            return Response(
                {'error': 'Alert type and description are required'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Create safety alert
        alert = WomenSafetyAlert.objects.create(
            user=user,
            alert_type=data['alert_type'],
            severity=data.get('severity', 'medium'),
            description=data['description'],
            current_location=data.get('current_location', {}),
            bus_location=data.get('bus_location', {}),
            contact_number=data.get('contact_number', ''),
            emergency_contacts=data.get('emergency_contacts', []),
            is_anonymous=data.get('is_anonymous', False)
        )
        
        # If booking is provided, associate it
        if data.get('booking_id'):
            try:
                booking = Booking.objects.get(id=data['booking_id'], user=user)
                alert.booking = booking
                alert.save()
            except Booking.DoesNotExist:
                pass  # Booking not found, continue without it
        
        response_data = {
            'id': str(alert.id),
            'alert_type': alert.alert_type,
            'severity': alert.severity,
            'status': alert.status,
            'description': alert.description,
            'created_at': alert.created_at.isoformat(),
            'message': 'Safety alert created successfully'
        }
        
        return Response(response_data, status=status.HTTP_201_CREATED)
        
    except Exception as e:
        logger.error(f"Error in create_safety_alert: {str(e)}")
        return Response(
            {'error': 'Failed to create safety alert'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([IsWomenOnly])
def safety_resources(request):
    """Get women's safety resources"""
    try:
        resources = WomenSafetyResource.objects.filter(is_active=True).order_by('-priority')
        
        # Filter by resource type if provided
        resource_type = request.GET.get('type')
        if resource_type:
            resources = resources.filter(resource_type=resource_type)
        
        data = [
            {
                'id': str(resource.id),
                'name': resource.name,
                'resource_type': resource.resource_type,
                'description': resource.description,
                'contact_number': resource.contact_number,
                'email': resource.email,
                'website': resource.website,
                'address': resource.address,
                'is_24_7': resource.is_24_7,
                'priority': resource.priority,
            }
            for resource in resources
        ]
        
        return Response(data, status=status.HTTP_200_OK)
        
    except Exception as e:
        logger.error(f"Error in safety_resources: {str(e)}")
        return Response(
            {'error': 'Failed to load safety resources'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['POST'])
@permission_classes([IsWomenOnly])
def emergency_sos(request):
    """Emergency SOS button - creates high priority alert"""
    try:
        user = request.user
        data = request.data
        
        # Create emergency alert with highest priority
        alert = WomenSafetyAlert.objects.create(
            user=user,
            alert_type='emergency',
            severity='critical',
            description=data.get('description', 'Emergency SOS activated'),
            current_location=data.get('current_location', {}),
            bus_location=data.get('bus_location', {}),
            contact_number=data.get('contact_number', user.phone or ''),
            emergency_contacts=data.get('emergency_contacts', []),
            is_anonymous=data.get('is_anonymous', False)
        )
        
        # If booking is provided, associate it
        if data.get('booking_id'):
            try:
                booking = Booking.objects.get(id=data['booking_id'], user=user)
                alert.booking = booking
                alert.save()
            except Booking.DoesNotExist:
                pass
        
        response_data = {
            'id': str(alert.id),
            'alert_type': alert.alert_type,
            'severity': alert.severity,
            'status': alert.status,
            'description': alert.description,
            'created_at': alert.created_at.isoformat(),
            'message': 'Emergency SOS alert created successfully'
        }
        
        return Response(response_data, status=status.HTTP_201_CREATED)
        
    except Exception as e:
        logger.error(f"Error in emergency_sos: {str(e)}")
        return Response(
            {'error': 'Failed to create emergency alert'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([IsWomenOnly])
def safety_tips(request):
    """Get women's safety tips and guidelines"""
    try:
        tips = [
            {
                'id': 1,
                'title': 'Share Your Travel Details',
                'description': 'Always share your travel details with family or friends before starting your journey.',
                'icon': 'share',
                'category': 'pre-travel'
            },
            {
                'id': 2,
                'title': 'Track Your Route',
                'description': 'Use GPS tracking to monitor your route and ensure the bus follows the designated path.',
                'icon': 'location',
                'category': 'during-travel'
            },
            {
                'id': 3,
                'title': 'Emergency Contacts Ready',
                'description': 'Keep emergency contacts easily accessible and save important helpline numbers.',
                'icon': 'phone',
                'category': 'emergency'
            },
            {
                'id': 4,
                'title': 'Sit Near Other Women',
                'description': 'Try to sit near other women passengers or families when possible.',
                'icon': 'people',
                'category': 'during-travel'
            },
            {
                'id': 5,
                'title': 'Trust Your Instincts',
                'description': 'If something feels wrong, don\'t hesitate to alert the driver or use the SOS button.',
                'icon': 'alert',
                'category': 'emergency'
            },
            {
                'id': 6,
                'title': 'Document Everything',
                'description': 'Take note of bus number, driver details, and timing of your journey.',
                'icon': 'document',
                'category': 'pre-travel'
            }
        ]
        
        return Response(tips, status=status.HTTP_200_OK)
        
    except Exception as e:
        logger.error(f"Error in safety_tips: {str(e)}")
        return Response(
            {'error': 'Failed to load safety tips'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
