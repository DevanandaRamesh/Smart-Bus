#!/usr/bin/env python
"""
ML Model Performance Monitoring Service
"""
import os
import time
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any
from django.conf import settings
from .ml_service import ml_loader

logger = logging.getLogger(__name__)


class MLPerformanceMonitor:
    """Monitor ML model performance and health"""
    
    def __init__(self):
        self.performance_log = []
        self.metrics_file = os.path.join(settings.ML_MODEL_PATH, "performance_metrics.json")
        self.load_metrics()
    
    def load_metrics(self):
        """Load existing metrics from file"""
        try:
            if os.path.exists(self.metrics_file):
                with open(self.metrics_file, 'r') as f:
                    data = json.load(f)
                    self.performance_log = data.get('performance_log', [])
        except Exception as e:
            logger.error(f"Error loading performance metrics: {e}")
            self.performance_log = []
    
    def save_metrics(self):
        """Save metrics to file"""
        try:
            os.makedirs(os.path.dirname(self.metrics_file), exist_ok=True)
            with open(self.metrics_file, 'w') as f:
                json.dump({
                    'performance_log': self.performance_log,
                    'last_updated': datetime.now().isoformat()
                }, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving performance metrics: {e}")
    
    def log_prediction(self, model_type: str, features: Dict, prediction: Any, 
                      execution_time: float, success: bool = True, error: str = None):
        """Log a prediction with performance metrics"""
        
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'model_type': model_type,
            'success': success,
            'execution_time_ms': execution_time * 1000,
            'error': error,
            'feature_count': len(features) if isinstance(features, dict) else 0,
            'prediction_summary': self._summarize_prediction(prediction)
        }
        
        self.performance_log.append(log_entry)
        
        # Keep only last 1000 entries
        if len(self.performance_log) > 1000:
            self.performance_log = self.performance_log[-1000:]
        
        # Save periodically
        if len(self.performance_log) % 10 == 0:
            self.save_metrics()
    
    def _summarize_prediction(self, prediction: Any) -> Dict:
        """Create a summary of the prediction for logging"""
        try:
            if isinstance(prediction, dict):
                summary = {}
                for key, value in prediction.items():
                    if isinstance(value, (int, float)):
                        summary[key] = value
                    elif isinstance(value, str) and len(value) > 50:
                        summary[key] = value[:50] + "..."
                    else:
                        summary[key] = str(value)
                return summary
            else:
                return {'value': str(prediction)[:100]}
        except Exception:
            return {'value': 'Unable to summarize'}
    
    def get_performance_stats(self, model_type: str = None, hours: int = 24) -> Dict:
        """Get performance statistics for a model"""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        # Filter logs
        filtered_logs = [
            log for log in self.performance_log 
            if datetime.fromisoformat(log['timestamp']) > cutoff_time
            and (model_type is None or log['model_type'] == model_type)
        ]
        
        if not filtered_logs:
            return {'error': 'No data available for the specified period'}
        
        # Calculate statistics
        total_predictions = len(filtered_logs)
        successful_predictions = sum(1 for log in filtered_logs if log['success'])
        failed_predictions = total_predictions - successful_predictions
        
        execution_times = [log['execution_time_ms'] for log in filtered_logs if log['success']]
        
        stats = {
            'period_hours': hours,
            'model_type': model_type or 'all',
            'total_predictions': total_predictions,
            'successful_predictions': successful_predictions,
            'failed_predictions': failed_predictions,
            'success_rate': (successful_predictions / total_predictions) * 100,
            'avg_execution_time_ms': sum(execution_times) / len(execution_times) if execution_times else 0,
            'min_execution_time_ms': min(execution_times) if execution_times else 0,
            'max_execution_time_ms': max(execution_times) if execution_times else 0,
            'recent_errors': [log['error'] for log in filtered_logs[-10:] if log['error']]
        }
        
        return stats
    
    def health_check(self) -> Dict:
        """Perform health check on ML models"""
        health_status = {
            'timestamp': datetime.now().isoformat(),
            'models': {},
            'overall_status': 'healthy'
        }
        
        # Test price prediction model
        try:
            start_time = time.time()
            test_features = {
                'source': 'Mumbai',
                'destination': 'Pune',
                'bus_type': 'AC Seater',
                'total_seats': 40,
                'duration': 3.0,
                'base_fare': 500
            }
            
            result = ml_loader.predict_price(test_features)
            execution_time = time.time() - start_time
            
            health_status['models']['price_prediction'] = {
                'status': 'healthy',
                'execution_time_ms': execution_time * 1000,
                'last_test': datetime.now().isoformat(),
                'sample_prediction': result.get('final_price', 0)
            }
            
            self.log_prediction('price_prediction', test_features, result, execution_time)
            
        except Exception as e:
            health_status['models']['price_prediction'] = {
                'status': 'unhealthy',
                'error': str(e),
                'last_test': datetime.now().isoformat()
            }
            health_status['overall_status'] = 'degraded'
        
        # Test fraud detection model
        try:
            start_time = time.time()
            test_features = {
                'source': 'Mumbai',
                'destination': 'Pune',
                'bus_type': 'AC Seater',
                'fare_price': 500,
                'duration': 3.0,
                'total_seats': 40
            }
            
            result = ml_loader.detect_fraud(test_features)
            execution_time = time.time() - start_time
            
            health_status['models']['fraud_detection'] = {
                'status': 'healthy',
                'execution_time_ms': execution_time * 1000,
                'last_test': datetime.now().isoformat(),
                'sample_prediction': result.get('is_fraud', False)
            }
            
            self.log_prediction('fraud_detection', test_features, result, execution_time)
            
        except Exception as e:
            health_status['models']['fraud_detection'] = {
                'status': 'unhealthy',
                'error': str(e),
                'last_test': datetime.now().isoformat()
            }
            health_status['overall_status'] = 'degraded'
        
        return health_status


# Global performance monitor instance
performance_monitor = MLPerformanceMonitor()
