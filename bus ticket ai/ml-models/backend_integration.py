
"""
Dynamic Pricing Backend Integration Helper
==========================================

This module provides helper functions for integrating the trained models
into a backend API for dynamic bus ticket pricing.

Usage:
    from backend_integration import DynamicPricingEngine
    
    engine = DynamicPricingEngine()
    price = engine.predict_price(input_data)
    fraud_score = engine.detect_fraud(input_data)
"""

import joblib
import json
import pandas as pd
import numpy as np
from datetime import datetime
import os

class DynamicPricingEngine:
    """Main class for dynamic pricing and fraud detection"""
    
    def __init__(self, model_dir="ml-models"):
        self.model_dir = model_dir
        self.price_model = None
        self.fraud_model = None
        self.price_metadata = None
        self.fraud_metadata = None
        self.feature_config = None
        self.categorical_encoders = None
        
        self._load_models()
        self._load_metadata()
    
    def _load_models(self):
        """Load trained models"""
        try:
            self.price_model = joblib.load(os.path.join(self.model_dir, 'dynamic_price_prediction_model.pkl'))
            self.fraud_model = joblib.load(os.path.join(self.model_dir, 'fraud_detection_model.pkl'))
            print(" Models loaded successfully")
        except Exception as e:
            print(f" Error loading models: {e}")
    
    def _load_metadata(self):
        """Load model metadata and configurations"""
        try:
            with open(os.path.join(self.model_dir, 'price_model_metadata.json'), 'r') as f:
                self.price_metadata = json.load(f)
            
            with open(os.path.join(self.model_dir, 'fraud_model_metadata.json'), 'r') as f:
                self.fraud_metadata = json.load(f)
            
            with open(os.path.join(self.model_dir, 'feature_engineering_config.json'), 'r') as f:
                self.feature_config = json.load(f)
            
            with open(os.path.join(self.model_dir, 'categorical_encoders.json'), 'r') as f:
                self.categorical_encoders = json.load(f)
            
            print(" Metadata loaded successfully")
        except Exception as e:
            print(f" Error loading metadata: {e}")
    
    def preprocess_input(self, input_data):
        """Preprocess input data for model prediction"""
        df = pd.DataFrame([input_data])
        
        # Convert date
        if 'Travel Date' in df.columns:
            df['Travel Date'] = pd.to_datetime(df['Travel Date'])
            df['Travel_Year'] = df['Travel Date'].dt.year
            df['Travel_Month'] = df['Travel Date'].dt.month
            df['Travel_Day'] = df['Travel Date'].dt.day
            df['Travel_DayOfWeek'] = df['Travel Date'].dt.dayofweek
            df['Is_Weekend'] = (df['Travel_DayOfWeek'] >= 5).astype(int)
        
        # Add season
        def get_season(month):
            if month in [12, 1, 2]:
                return 'Winter'
            elif month in [3, 4, 5]:
                return 'Summer'
            elif month in [6, 7, 8, 9]:
                return 'Monsoon'
            else:
                return 'Post-Monsoon'
        
        df['Season'] = df['Travel_Month'].apply(get_season)
        
        # Peak season
        peak_months = [4, 5, 10, 11, 12]
        df['Is_Peak_Season'] = df['Travel_Month'].isin(peak_months).astype(int)
        
        # Estimated distance
        df['Estimated_Distance'] = df['Duration (hours)'] * 60
        
        # Bus comfort level
        bus_comfort_mapping = {
            'Non-AC Seater': 1,
            'AC Seater': 2,
            'Non-AC Sleeper': 2,
            'AC Sleeper': 3,
            'Volvo': 4,
            'Luxury': 5
        }
        df['Bus_Comfort_Level'] = df['Bus Type'].map(bus_comfort_mapping).fillna(2)
        
        # Time-based features
        current_date = pd.Timestamp.now()
        if 'Travel Date' in df.columns:
            df['Days_Until_Travel'] = max(1, (df['Travel Date'].iloc[0] - current_date).days)
        else:
            df['Days_Until_Travel'] = 30  # Default
        
        df['Urgency_Factor'] = 1 / (1 + df['Days_Until_Travel'] / 30)
        df['Is_Early_Bird'] = (df['Days_Until_Travel'] >= 30).astype(int)
        df['Is_Last_Minute'] = (df['Days_Until_Travel'] <= 3).astype(int)
        
        return df
    
    def predict_price(self, input_data):
        """Predict dynamic price for given input"""
        try:
            # Preprocess input
            processed_data = self.preprocess_input(input_data)
            
            # Make prediction
            predicted_price = self.price_model.predict(processed_data)[0]
            
            # Calculate confidence (simplified)
            confidence = max(0.8, min(0.95, 1.0 - abs(predicted_price - input_data.get('Fare Price (INR)', predicted_price)) / predicted_price))
            
            return {
                'predicted_price': round(predicted_price, 2),
                'confidence': round(confidence, 3),
                'model_used': self.price_metadata['model_name'],
                'model_version': self.price_metadata['model_version'],
                'timestamp': datetime.now().isoformat()
            }
        except Exception as e:
            return {'error': str(e)}
    
    def detect_fraud(self, input_data):
        """Detect fraud for given booking"""
        try:
            # Preprocess input
            processed_data = self.preprocess_input(input_data)
            
            # Make prediction
            fraud_probability = self.fraud_model.predict_proba(processed_data)[0][1]
            fraud_prediction = int(fraud_probability >= 0.5)
            
            return {
                'is_fraud': fraud_prediction,
                'fraud_probability': round(fraud_probability, 4),
                'risk_level': 'High' if fraud_probability > 0.7 else 'Medium' if fraud_probability > 0.3 else 'Low',
                'model_used': self.fraud_metadata['model_name'],
                'model_version': self.fraud_metadata['model_version'],
                'timestamp': datetime.now().isoformat()
            }
        except Exception as e:
            return {'error': str(e)}
    
    def calculate_dynamic_discount(self, input_data, predicted_price):
        """Calculate dynamic discount based on various factors"""
        try:
            discount = 0
            
            # Low demand discount
            occupancy_rate = input_data.get('Occupancy_Rate', 0.7)
            if occupancy_rate < 0.4:
                discount += 0.15
            
            # Early bird discount
            days_until_travel = input_data.get('Days_Until_Travel', 30)
            if days_until_travel >= 30:
                discount += 0.10
            
            # Membership discount
            customer_segment = input_data.get('Customer_Segment', 'Regular')
            if customer_segment == 'Silver':
                discount += 0.05
            elif customer_segment == 'Gold':
                discount += 0.10
            elif customer_segment == 'Platinum':
                discount += 0.15
            
            # Off-peak discount
            is_peak_season = input_data.get('Is_Peak_Season', False)
            is_weekend = input_data.get('Is_Weekend', False)
            if not is_peak_season and not is_weekend:
                discount += 0.05
            
            # Cap discount at 30%
            discount = min(discount, 0.30)
            
            discounted_price = predicted_price * (1 - discount)
            
            return {
                'original_price': round(predicted_price, 2),
                'discount_rate': round(discount, 4),
                'discount_amount': round(predicted_price * discount, 2),
                'discounted_price': round(discounted_price, 2),
                'discount_reasons': self._get_discount_reasons(input_data, discount)
            }
        except Exception as e:
            return {'error': str(e)}
    
    def _get_discount_reasons(self, input_data, discount):
        """Get reasons for applied discounts"""
        reasons = []
        
        if input_data.get('Occupancy_Rate', 0.7) < 0.4:
            reasons.append('Low demand')
        
        if input_data.get('Days_Until_Travel', 30) >= 30:
            reasons.append('Early bird booking')
        
        if input_data.get('Customer_Segment', 'Regular') != 'Regular':
            reasons.append(f"{input_data.get('Customer_Segment')} membership")
        
        if not input_data.get('Is_Peak_Season', False) and not input_data.get('Is_Weekend', False):
            reasons.append('Off-peak travel')
        
        return reasons
    
    def get_model_info(self):
        """Get information about loaded models"""
        return {
            'price_model': {
                'name': self.price_metadata['model_name'],
                'type': self.price_metadata['model_type'],
                'version': self.price_metadata['model_version'],
                'performance': self.price_metadata['performance_metrics'],
                'training_date': self.price_metadata['training_date']
            },
            'fraud_model': {
                'name': self.fraud_metadata['model_name'],
                'type': self.fraud_metadata['model_type'],
                'version': self.fraud_metadata['model_version'],
                'performance': self.fraud_metadata['performance_metrics'],
                'training_date': self.fraud_metadata['training_date']
            }
        }

# Example usage
if __name__ == "__main__":
    # Initialize the engine
    engine = DynamicPricingEngine()
    
    # Example input data
    sample_input = {
        'Agency': 'RedBus',
        'Source': 'Mumbai',
        'Destination': 'Pune',
        'Bus Type': 'Volvo',
        'Travel Date': '2024-12-15',
        'Duration (hours)': 3.5,
        'Total Seats': 45,
        'Occupancy_Rate': 0.6,
        'Customer_Segment': 'Gold'
    }
    
    # Get predictions
    price_result = engine.predict_price(sample_input)
    fraud_result = engine.detect_fraud(sample_input)
    
    if 'predicted_price' in price_result:
        discount_result = engine.calculate_dynamic_discount(
            sample_input, 
            price_result['predicted_price']
        )
        
        print("Price Prediction Result:")
        print(json.dumps(price_result, indent=2))
        print("\nDiscount Calculation:")
        print(json.dumps(discount_result, indent=2))
    
    print("\nFraud Detection Result:")
    print(json.dumps(fraud_result, indent=2))
