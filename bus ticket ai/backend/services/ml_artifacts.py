import os
from datetime import date, datetime
from typing import Optional, Union


TRAINING_DATASET_FILENAME = "indian_bus_fare_dataset.csv"

PRICE_MODEL_FILENAME = "bus_price_prediction_model.pkl"
PRICE_METADATA_FILENAME = "price_model_metadata.json"

DEMAND_MODEL_FILENAME = "demand_forecast_model.pkl"
DEMAND_METADATA_FILENAME = "demand_model_metadata.json"
DEMAND_PROFILE_FILENAME = "demand_feature_profile.json"

FRAUD_MODEL_FILENAME = "fraud_detection_model.pkl"
FRAUD_METADATA_FILENAME = "fraud_model_metadata.json"

RETRAINING_LOG_FILENAME = "retraining_log.json"

REQUIRED_DATASET_COLUMNS = [
    "Agency",
    "Source",
    "Destination",
    "Bus Type",
    "Travel Date",
    "Fare Price (INR)",
    "Total Seats",
    "Duration (hours)",
]

PEAK_SEASON_MONTHS = {4, 5, 10, 11, 12}
DATE_FORMAT = "%Y-%m-%d"


def dataset_file(dataset_root: str) -> str:
    return os.path.join(dataset_root, TRAINING_DATASET_FILENAME)


def route_key(source: str, destination: str) -> str:
    source_name = str(source or "").strip().lower()
    destination_name = str(destination or "").strip().lower()
    return f"{source_name}|||{destination_name}"


def is_peak_season(month: int) -> int:
    return int(int(month) in PEAK_SEASON_MONTHS)


def parse_travel_date(value: Optional[Union[str, date, datetime]]) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str) and value.strip():
        return datetime.fromisoformat(value.strip()).date()
    return datetime.utcnow().date()
