
# Dynamic Bus Ticket Pricing API Documentation

## Overview
This API provides dynamic pricing and fraud detection capabilities for bus ticket booking systems.

## Endpoints

### 1. Predict Dynamic Price
**POST** `/api/v1/predict-price`

**Request Body:**
```json
{
    "Agency": "RedBus",
    "Source": "Mumbai",
    "Destination": "Pune",
    "Bus Type": "Volvo",
    "Travel Date": "2024-12-15",
    "Duration (hours)": 3.5,
    "Total Seats": 45,
    "Occupancy_Rate": 0.6,
    "Customer_Segment": "Gold"
}
```

**Response:**
```json
{
    "predicted_price": 1850.75,
    "confidence": 0.923,
    "model_used": "XGBoost",
    "model_version": "1.0.0",
    "timestamp": "2024-12-01T10:30:00"
}
```

### 2. Detect Fraud
**POST** `/api/v1/detect-fraud`

**Request Body:** Same as price prediction

**Response:**
```json
{
    "is_fraud": 0,
    "fraud_probability": 0.0234,
    "risk_level": "Low",
    "model_used": "RandomForest",
    "model_version": "1.0.0",
    "timestamp": "2024-12-01T10:30:00"
}
```

### 3. Calculate Dynamic Discount
**POST** `/api/v1/calculate-discount`

**Request Body:** Same as price prediction + predicted_price

**Response:**
```json
{
    "original_price": 1850.75,
    "discount_rate": 0.1500,
    "discount_amount": 277.61,
    "discounted_price": 1573.14,
    "discount_reasons": ["Gold membership", "Early bird booking"]
}
```

### 4. Model Information
**GET** `/api/v1/model-info`

**Response:**
```json
{
    "price_model": {
        "name": "XGBoost",
        "type": "regression",
        "version": "1.0.0",
        "performance": {
            "mae": 45.23,
            "r2_score": 0.8945,
            "accuracy_within_10_percent": 87.3
        }
    },
    "fraud_model": {
        "name": "RandomForest",
        "type": "classification",
        "version": "1.0.0",
        "performance": {
            "accuracy": 0.9456,
            "f1_score": 0.8923,
            "auc_roc": 0.9234
        }
    }
}
```

## Error Handling
All endpoints return error responses in the following format:
```json
{
    "error": "Error description",
    "timestamp": "2024-12-01T10:30:00"
}
```

## Rate Limiting
- 100 requests per minute per IP address
- 1000 requests per hour per API key

## Authentication
API key required for all endpoints. Include in header:
`Authorization: Bearer YOUR_API_KEY`
