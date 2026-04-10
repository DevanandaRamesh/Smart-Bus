from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.utils import timezone
from datetime import datetime, timedelta
import json
import os

# Import ML services
from core.models import BusSchedule
from services.fraud_service import FraudDetectionService
from services.ml_service import ml_loader
from services.performance_monitor import performance_monitor
from services.model_retrainer import ml_retrainer


def _ensure_admin_access(request):
    user = request.user
    if user.is_authenticated and (user.is_superuser or getattr(user, "role", "") == "admin"):
        return None
    return Response(
        {"error": "Admin access required"},
        status=status.HTTP_403_FORBIDDEN,
    )


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def ml_dashboard(request):
    """ML Dashboard with model performance and statistics"""
    admin_error = _ensure_admin_access(request)
    if admin_error:
        return admin_error

    try:
        ml_loader.load_models()
        # Get model health status
        health_status = performance_monitor.health_check()
        
        # Get performance stats
        price_stats = performance_monitor.get_performance_stats('price_prediction', hours=24)
        fraud_stats = performance_monitor.get_performance_stats('fraud_detection', hours=24)
        
        # Get model metadata
        model_metadata = _get_model_metadata()
        
        # Get recent retraining history
        retraining_history = _get_retraining_history()
        
        dashboard_data = {
            'timestamp': timezone.now().isoformat(),
            'model_health': health_status,
            'performance_stats': {
                'price_prediction': price_stats,
                'fraud_detection': fraud_stats
            },
            'model_metadata': model_metadata,
            'retraining_history': retraining_history,
            'system_info': {
                'models_loaded': ml_loader.models_loaded,
                'price_model_available': ml_loader.price_model is not None,
                'demand_model_available': ml_loader.demand_model is not None,
                'fraud_model_available': ml_loader.fraud_model is not None
            }
        }
        
        return Response(dashboard_data)
        
    except Exception as e:
        return Response(
            {"error": f"Failed to load dashboard data: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def trigger_retraining(request):
    """Trigger model retraining pipeline"""
    admin_error = _ensure_admin_access(request)
    if admin_error:
        return admin_error

    try:
        # Run retraining pipeline
        results = ml_retrainer.run_retraining_pipeline()
        
        return Response({
            'message': 'Retraining pipeline completed',
            'results': results
        })
        
    except Exception as e:
        return Response(
            {"error": f"Retraining failed: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def model_performance(request):
    """Get detailed model performance metrics"""
    admin_error = _ensure_admin_access(request)
    if admin_error:
        return admin_error

    try:
        # Get query parameters
        model_type = request.GET.get('model_type')
        hours = int(request.GET.get('hours', 24))
        
        # Get performance stats
        stats = performance_monitor.get_performance_stats(model_type, hours)
        
        return Response(stats)
        
    except Exception as e:
        return Response(
            {"error": f"Failed to get performance data: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def test_models(request):
    """Test ML models with real schedule data from the database."""
    admin_error = _ensure_admin_access(request)
    if admin_error:
        return admin_error

    try:
        sample_schedule = (
            BusSchedule.objects.select_related("bus", "bus__route", "bus__agency")
            .filter(is_active=True, bus__is_active=True, bus__route__is_active=True)
            .order_by("-departure_time")
            .first()
        )
        if not sample_schedule:
            return Response(
                {"error": "No active schedule available to test ML models"},
                status=status.HTTP_404_NOT_FOUND,
            )

        occupancy_rate = (
            (sample_schedule.bus.total_seats - sample_schedule.available_seats)
            / sample_schedule.bus.total_seats
            if sample_schedule.bus.total_seats
            else 0
        )
        days_until_travel = max(
            (sample_schedule.departure_time.date() - timezone.now().date()).days,
            0,
        )
        test_results = {}

        demand_result = ml_loader.predict_demand(
            source=sample_schedule.bus.route.source,
            destination=sample_schedule.bus.route.destination,
            travel_date=sample_schedule.departure_time.date(),
        )
        test_results['demand_forecast'] = {
            'success': True,
            'result': demand_result
        }
        
        # Test price prediction
        price_features = {
            'agency': sample_schedule.bus.agency.name,
            'source': sample_schedule.bus.route.source,
            'destination': sample_schedule.bus.route.destination,
            'bus_type': sample_schedule.bus.bus_type.replace('_', ' ').title(),
            'total_seats': sample_schedule.bus.total_seats,
            'duration': float(sample_schedule.bus.route.duration),
            'base_fare': float(sample_schedule.base_price),
            'occupancy_rate': occupancy_rate,
            'is_weekend': int(sample_schedule.departure_time.weekday() >= 5),
            'is_peak_season': int(sample_schedule.departure_time.month in [4, 5, 10, 11, 12]),
            'days_until_travel': days_until_travel,
            'route_frequency': BusSchedule.objects.filter(bus__route=sample_schedule.bus.route).count(),
            'route_complexity': sample_schedule.bus.route.buses.values('agency').distinct().count(),
            'estimated_distance': float(sample_schedule.bus.route.distance),
            'bus_comfort_level': sample_schedule.bus.comfort_level,
        }
        
        price_result = ml_loader.predict_price(price_features)
        test_results['price_prediction'] = {
            'success': True,
            'result': price_result
        }
        
        # Test fraud detection
        fraud_service = FraudDetectionService()
        booking_data = {
            'agency': sample_schedule.bus.agency.name,
            'source': sample_schedule.bus.route.source,
            'destination': sample_schedule.bus.route.destination,
            'bus_type': sample_schedule.bus.bus_type.replace('_', ' ').title(),
            'fare_price': float(sample_schedule.base_price),
            'duration': float(sample_schedule.bus.route.duration),
            'total_seats': sample_schedule.bus.total_seats,
            'occupancy_rate': occupancy_rate,
            'days_until_travel': days_until_travel,
            'is_peak_season': int(sample_schedule.departure_time.month in [4, 5, 10, 11, 12]),
            'is_weekend': int(sample_schedule.departure_time.weekday() >= 5),
            'bus_comfort_level': sample_schedule.bus.comfort_level,
            'seat_numbers': [],
        }
        fraud_features = {
            'agency': booking_data['agency'],
            'source': booking_data['source'],
            'destination': booking_data['destination'],
            'bus_type': booking_data['bus_type'],
            'fare_price': booking_data['fare_price'],
            'duration': booking_data['duration'],
            'total_seats': booking_data['total_seats'],
            'occupancy_rate': booking_data['occupancy_rate'],
            'price_anomaly_score': fraud_service._calculate_price_anomaly(booking_data),
            'booking_pattern_score': fraud_service._calculate_booking_pattern_score(
                booking_data,
                request.user,
            ),
        }
        
        fraud_result = ml_loader.detect_fraud(fraud_features)
        test_results['fraud_detection'] = {
            'success': True,
            'result': fraud_result
        }
        
        return Response({
            'message': 'Model tests completed successfully',
            'sample_schedule_id': str(sample_schedule.id),
            'test_results': test_results,
            'timestamp': timezone.now().isoformat()
        })
        
    except Exception as e:
        return Response(
            {"error": f"Model testing failed: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


def _get_model_metadata():
    """Get model metadata from files"""
    metadata = {}
    
    try:
        # Price model metadata
        price_metadata_path = os.path.join(ml_loader.model_path, 'price_model_metadata.json')
        if os.path.exists(price_metadata_path):
            with open(price_metadata_path, 'r') as f:
                metadata['price_model'] = json.load(f)

        demand_metadata_path = os.path.join(ml_loader.model_path, 'demand_model_metadata.json')
        if os.path.exists(demand_metadata_path):
            with open(demand_metadata_path, 'r') as f:
                metadata['demand_model'] = json.load(f)
        
        # Fraud model metadata
        fraud_metadata_path = os.path.join(ml_loader.model_path, 'fraud_model_metadata.json')
        if os.path.exists(fraud_metadata_path):
            with open(fraud_metadata_path, 'r') as f:
                metadata['fraud_model'] = json.load(f)
                
    except Exception as e:
        metadata['error'] = str(e)
    
    return metadata


def _get_retraining_history():
    """Get retraining history"""
    try:
        retraining_log_path = os.path.join(ml_loader.model_path, 'retraining_log.json')
        if os.path.exists(retraining_log_path):
            with open(retraining_log_path, 'r') as f:
                return json.load(f)[-10:]  # Return last 10 entries
    except Exception:
        pass
    
    return []


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def ml_insights(request):
    """Get ML insights and recommendations"""
    admin_error = _ensure_admin_access(request)
    if admin_error:
        return admin_error

    try:
        insights = {
            'model_performance_trends': _get_performance_trends(),
            'feature_importance': _get_feature_importance(),
            'recommendations': _get_recommendations(),
            'anomaly_detection': _detect_anomalies()
        }
        
        return Response(insights)
        
    except Exception as e:
        return Response(
            {"error": f"Failed to get ML insights: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


def _get_performance_trends():
    """Get performance trends over time"""
    try:
        # Get last 7 days of performance data
        trends = {}
        for i in range(7):
            date = timezone.now() - timedelta(days=i)
            date_str = date.strftime('%Y-%m-%d')
            
            price_stats = performance_monitor.get_performance_stats('price_prediction', hours=24)
            fraud_stats = performance_monitor.get_performance_stats('fraud_detection', hours=24)
            
            trends[date_str] = {
                'price_success_rate': price_stats.get('success_rate', 0),
                'fraud_success_rate': fraud_stats.get('success_rate', 0),
                'avg_execution_time': (price_stats.get('avg_execution_time_ms', 0) + 
                                     fraud_stats.get('avg_execution_time_ms', 0)) / 2
            }
        
        return trends
        
    except Exception:
        return {}


def _get_feature_importance():
    """Get feature importance from models"""
    try:
        metadata = _get_model_metadata()
        importance = {}
        
        if 'price_model' in metadata and 'feature_importance' in metadata['price_model']:
            importance['price_model'] = metadata['price_model']['feature_importance']
        
        if 'fraud_model' in metadata and 'feature_importance' in metadata['fraud_model']:
            importance['fraud_model'] = metadata['fraud_model']['feature_importance']
        
        return importance
        
    except Exception:
        return {}


def _get_recommendations():
    """Get ML system recommendations"""
    recommendations = []
    
    try:
        # Check performance stats
        price_stats = performance_monitor.get_performance_stats('price_prediction', hours=24)
        fraud_stats = performance_monitor.get_performance_stats('fraud_detection', hours=24)
        
        # Performance recommendations
        if price_stats.get('success_rate', 100) < 95:
            recommendations.append({
                'type': 'performance',
                'priority': 'high',
                'message': 'Price prediction model success rate is below 95%',
                'action': 'Consider retraining the model with fresh data'
            })
        
        if fraud_stats.get('success_rate', 100) < 95:
            recommendations.append({
                'type': 'performance',
                'priority': 'high',
                'message': 'Fraud detection model success rate is below 95%',
                'action': 'Review fraud patterns and retrain model'
            })
        
        # Execution time recommendations
        if price_stats.get('avg_execution_time_ms', 0) > 1000:
            recommendations.append({
                'type': 'performance',
                'priority': 'medium',
                'message': 'Price prediction model is taking more than 1 second to execute',
                'action': 'Consider model optimization or feature reduction'
            })
        
        # Model age recommendations
        metadata = _get_model_metadata()
        if 'price_model' in metadata:
            training_date = metadata['price_model'].get('training_date')
            if training_date:
                training_datetime = datetime.fromisoformat(training_date.replace('Z', '+00:00'))
                days_old = (timezone.now() - training_datetime).days
                
                if days_old > 30:
                    recommendations.append({
                        'type': 'maintenance',
                        'priority': 'medium',
                        'message': f'Price model is {days_old} days old',
                        'action': 'Consider retraining with recent data'
                    })
        
        return recommendations
        
    except Exception:
        return []


def _detect_anomalies():
    """Detect anomalies in ML system"""
    anomalies = []
    
    try:
        # Check for unusual error patterns
        recent_logs = performance_monitor.performance_log[-100:]  # Last 100 predictions
        
        # Count errors by model type
        price_errors = sum(1 for log in recent_logs 
                          if log['model_type'] == 'price_prediction' and not log['success'])
        fraud_errors = sum(1 for log in recent_logs 
                           if log['model_type'] == 'fraud_detection' and not log['success'])
        
        # Detect anomaly if error rate is high
        if price_errors > 10:
            anomalies.append({
                'type': 'high_error_rate',
                'model': 'price_prediction',
                'message': f'High error rate detected: {price_errors} errors in last 100 predictions',
                'severity': 'high'
            })
        
        if fraud_errors > 10:
            anomalies.append({
                'type': 'high_error_rate',
                'model': 'fraud_detection',
                'message': f'High error rate detected: {fraud_errors} errors in last 100 predictions',
                'severity': 'high'
            })
        
        return anomalies
        
    except Exception:
        return []
