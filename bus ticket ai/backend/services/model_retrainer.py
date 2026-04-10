#!/usr/bin/env python
"""
Real-data ML retraining pipeline for bus demand, pricing, and anomaly detection.
"""

import json
import logging
import os
from datetime import datetime
from typing import Any, Dict, Tuple

import joblib
import numpy as np
import pandas as pd
from django.conf import settings
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .ml_artifacts import (
    DATE_FORMAT,
    DEMAND_METADATA_FILENAME,
    DEMAND_MODEL_FILENAME,
    DEMAND_PROFILE_FILENAME,
    FRAUD_METADATA_FILENAME,
    FRAUD_MODEL_FILENAME,
    PEAK_SEASON_MONTHS,
    PRICE_METADATA_FILENAME,
    PRICE_MODEL_FILENAME,
    REQUIRED_DATASET_COLUMNS,
    RETRAINING_LOG_FILENAME,
    TRAINING_DATASET_FILENAME,
    dataset_file,
    route_key,
)

logger = logging.getLogger(__name__)


class MLModelRetrainer:
    """Train all ML artifacts using only the real dataset in the project."""

    def __init__(self):
        self.model_path = settings.ML_MODEL_PATH
        self.dataset_path = settings.DATASET_PATH
        self.retrain_log = []

    def load_dataset(self) -> pd.DataFrame:
        """Load and clean the dataset used across all ML modules."""
        csv_path = dataset_file(self.dataset_path)
        if not os.path.exists(csv_path):
            raise FileNotFoundError(f"Dataset not found at {csv_path}")

        df = pd.read_csv(csv_path)
        missing_columns = [column for column in REQUIRED_DATASET_COLUMNS if column not in df.columns]
        if missing_columns:
            raise ValueError(f"Dataset is missing required columns: {missing_columns}")

        df = df[REQUIRED_DATASET_COLUMNS].copy()
        df["Travel Date"] = pd.to_datetime(df["Travel Date"], errors="coerce")
        df["Fare Price (INR)"] = pd.to_numeric(df["Fare Price (INR)"], errors="coerce")
        df["Total Seats"] = pd.to_numeric(df["Total Seats"], errors="coerce")
        df["Duration (hours)"] = pd.to_numeric(df["Duration (hours)"], errors="coerce")

        for column in ["Agency", "Source", "Destination", "Bus Type"]:
            df[column] = df[column].astype(str).str.strip()

        df = df.dropna(subset=REQUIRED_DATASET_COLUMNS)
        df = df[
            (df["Fare Price (INR)"] > 0)
            & (df["Total Seats"] > 0)
            & (df["Duration (hours)"] > 0)
        ].reset_index(drop=True)

        if df.empty:
            raise ValueError("Dataset is empty after cleaning")

        return self._engineer_base_features(df)

    def _engineer_base_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create only features that can be derived from real columns."""
        df = df.copy()
        df["Travel_Year"] = df["Travel Date"].dt.year
        df["Travel_Month"] = df["Travel Date"].dt.month
        df["Travel_Day"] = df["Travel Date"].dt.day
        df["Travel_DayOfWeek"] = df["Travel Date"].dt.dayofweek
        df["Is_Weekend"] = (df["Travel_DayOfWeek"] >= 5).astype(int)
        df["Is_Peak_Season"] = df["Travel_Month"].isin(PEAK_SEASON_MONTHS).astype(int)
        df["Price_Per_Seat"] = df["Fare Price (INR)"] / df["Total Seats"]
        df["Price_Per_Hour"] = df["Fare Price (INR)"] / df["Duration (hours)"]
        df["Route_Key"] = df.apply(
            lambda row: route_key(row["Source"], row["Destination"]), axis=1
        )
        return df

    def _create_preprocessor(
        self, categorical_columns: list[str], numeric_columns: list[str]
    ) -> ColumnTransformer:
        """Shared preprocessing pipeline for structured tabular data."""
        categorical_transformer = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="most_frequent")),
                (
                    "encoder",
                    OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                ),
            ]
        )
        numeric_transformer = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
            ]
        )

        return ColumnTransformer(
            transformers=[
                ("categorical", categorical_transformer, categorical_columns),
                ("numeric", numeric_transformer, numeric_columns),
            ]
        )

    def _prepare_price_data(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series, list[str], list[str]]:
        feature_columns = [
            "Agency",
            "Source",
            "Destination",
            "Bus Type",
            "Total Seats",
            "Duration (hours)",
            "Travel_Year",
            "Travel_Month",
            "Travel_DayOfWeek",
            "Is_Weekend",
            "Is_Peak_Season",
        ]
        categorical_columns = ["Agency", "Source", "Destination", "Bus Type"]
        numeric_columns = [column for column in feature_columns if column not in categorical_columns]
        features = df[feature_columns].copy()
        target = df["Fare Price (INR)"].copy()
        return features, target, categorical_columns, numeric_columns

    def _build_route_profiles(self, route_daily: pd.DataFrame) -> Dict[str, Any]:
        """Persist route-level historical summaries for future-demand inference."""
        profiles: Dict[str, Any] = {
            "global": {
                "avg_daily_demand": round(float(route_daily["trip_count"].mean()), 4),
                "avg_fare": round(float(route_daily["avg_fare"].mean()), 4),
                "avg_duration": round(float(route_daily["avg_duration"].mean()), 4),
                "avg_seat_supply": round(float(route_daily["total_seat_supply"].mean()), 4),
                "agency_count": round(float(route_daily["unique_agencies"].mean()), 4),
            },
            "routes": {},
            "route_month": {},
            "route_weekday": {},
        }

        route_summary = (
            route_daily.groupby("Route_Key")
            .agg(
                avg_daily_demand=("trip_count", "mean"),
                avg_fare=("avg_fare", "mean"),
                avg_duration=("avg_duration", "mean"),
                avg_seat_supply=("total_seat_supply", "mean"),
                agency_count=("unique_agencies", "mean"),
            )
            .reset_index()
        )
        for _, row in route_summary.iterrows():
            profiles["routes"][row["Route_Key"]] = {
                "avg_daily_demand": round(float(row["avg_daily_demand"]), 4),
                "avg_fare": round(float(row["avg_fare"]), 4),
                "avg_duration": round(float(row["avg_duration"]), 4),
                "avg_seat_supply": round(float(row["avg_seat_supply"]), 4),
                "agency_count": round(float(row["agency_count"]), 4),
            }

        route_month = (
            route_daily.groupby(["Route_Key", "Travel_Month"])["trip_count"]
            .mean()
            .reset_index()
        )
        for _, row in route_month.iterrows():
            profiles["route_month"][f"{row['Route_Key']}|||{int(row['Travel_Month'])}"] = round(
                float(row["trip_count"]), 4
            )

        route_weekday = (
            route_daily.groupby(["Route_Key", "Travel_DayOfWeek"])["trip_count"]
            .mean()
            .reset_index()
        )
        for _, row in route_weekday.iterrows():
            profiles["route_weekday"][
                f"{row['Route_Key']}|||{int(row['Travel_DayOfWeek'])}"
            ] = round(float(row["trip_count"]), 4)

        return profiles

    def _prepare_demand_data(
        self, df: pd.DataFrame
    ) -> Tuple[pd.DataFrame, pd.Series, list[str], list[str], pd.Series, Dict[str, Any]]:
        route_daily = (
            df.groupby(["Source", "Destination", "Travel Date"])
            .agg(
                trip_count=("Agency", "size"),
                avg_fare=("Fare Price (INR)", "mean"),
                avg_duration=("Duration (hours)", "mean"),
                total_seat_supply=("Total Seats", "sum"),
                unique_agencies=("Agency", "nunique"),
            )
            .reset_index()
            .sort_values("Travel Date")
            .reset_index(drop=True)
        )

        route_daily["Route_Key"] = route_daily.apply(
            lambda row: route_key(row["Source"], row["Destination"]), axis=1
        )
        route_daily["Travel_Month"] = route_daily["Travel Date"].dt.month
        route_daily["Travel_DayOfWeek"] = route_daily["Travel Date"].dt.dayofweek
        route_daily["Is_Weekend"] = (route_daily["Travel_DayOfWeek"] >= 5).astype(int)
        route_daily["Is_Peak_Season"] = route_daily["Travel_Month"].isin(
            PEAK_SEASON_MONTHS
        ).astype(int)

        profiles = self._build_route_profiles(route_daily)
        global_profile = profiles["global"]

        route_daily["Route_Avg_Demand"] = route_daily["Route_Key"].map(
            lambda key: profiles["routes"].get(key, {}).get(
                "avg_daily_demand", global_profile["avg_daily_demand"]
            )
        )
        route_daily["Route_Month_Avg_Demand"] = route_daily.apply(
            lambda row: profiles["route_month"].get(
                f"{row['Route_Key']}|||{int(row['Travel_Month'])}",
                row["Route_Avg_Demand"],
            ),
            axis=1,
        )
        route_daily["Route_Weekday_Avg_Demand"] = route_daily.apply(
            lambda row: profiles["route_weekday"].get(
                f"{row['Route_Key']}|||{int(row['Travel_DayOfWeek'])}",
                row["Route_Avg_Demand"],
            ),
            axis=1,
        )
        route_daily["Route_Avg_Fare"] = route_daily["Route_Key"].map(
            lambda key: profiles["routes"].get(key, {}).get(
                "avg_fare", global_profile["avg_fare"]
            )
        )
        route_daily["Route_Avg_Duration"] = route_daily["Route_Key"].map(
            lambda key: profiles["routes"].get(key, {}).get(
                "avg_duration", global_profile["avg_duration"]
            )
        )
        route_daily["Route_Avg_Seat_Supply"] = route_daily["Route_Key"].map(
            lambda key: profiles["routes"].get(key, {}).get(
                "avg_seat_supply", global_profile["avg_seat_supply"]
            )
        )
        route_daily["Route_Agency_Count"] = route_daily["Route_Key"].map(
            lambda key: profiles["routes"].get(key, {}).get(
                "agency_count", global_profile["agency_count"]
            )
        )

        feature_columns = [
            "Source",
            "Destination",
            "Travel_Month",
            "Travel_DayOfWeek",
            "Is_Weekend",
            "Is_Peak_Season",
            "Route_Avg_Demand",
            "Route_Month_Avg_Demand",
            "Route_Weekday_Avg_Demand",
            "Route_Avg_Fare",
            "Route_Avg_Duration",
            "Route_Avg_Seat_Supply",
            "Route_Agency_Count",
        ]
        categorical_columns = ["Source", "Destination"]
        numeric_columns = [column for column in feature_columns if column not in categorical_columns]
        features = route_daily[feature_columns].copy()
        target = route_daily["trip_count"].copy()
        dates = route_daily["Travel Date"].copy()
        return features, target, categorical_columns, numeric_columns, dates, profiles

    def _prepare_fraud_data(
        self, df: pd.DataFrame
    ) -> Tuple[pd.DataFrame, list[str], list[str]]:
        features = df[
            [
                "Agency",
                "Source",
                "Destination",
                "Bus Type",
                "Fare Price (INR)",
                "Total Seats",
                "Duration (hours)",
                "Price_Per_Seat",
                "Price_Per_Hour",
            ]
        ].copy()
        categorical_columns = ["Agency", "Source", "Destination", "Bus Type"]
        numeric_columns = [column for column in features.columns if column not in categorical_columns]
        return features, categorical_columns, numeric_columns

    def _extract_feature_importance(self, pipeline: Pipeline) -> Dict[str, float]:
        """Map pipeline feature importance back to transformed feature names when available."""
        model = pipeline.named_steps.get("model")
        preprocessor = pipeline.named_steps.get("preprocessor")
        if model is None or preprocessor is None or not hasattr(model, "feature_importances_"):
            return {}

        try:
            feature_names = preprocessor.get_feature_names_out()
            return {
                feature_name: round(float(importance), 6)
                for feature_name, importance in zip(feature_names, model.feature_importances_)
            }
        except Exception:
            return {}

    def _train_regressor(
        self,
        model_name: str,
        features: pd.DataFrame,
        target: pd.Series,
        categorical_columns: list[str],
        numeric_columns: list[str],
        model_filename: str,
        metadata_filename: str,
        split_dates: pd.Series | None = None,
    ) -> Dict[str, Any]:
        """Train a regression pipeline and persist model + metadata."""
        preprocessor = self._create_preprocessor(categorical_columns, numeric_columns)
        pipeline = Pipeline(
            steps=[
                ("preprocessor", preprocessor),
                (
                    "model",
                    RandomForestRegressor(
                        n_estimators=120,
                        max_depth=14,
                        min_samples_leaf=3,
                        random_state=42,
                        n_jobs=-1,
                    ),
                ),
            ]
        )

        if split_dates is not None:
            sorted_index = split_dates.sort_values().index
            features = features.loc[sorted_index].reset_index(drop=True)
            target = target.loc[sorted_index].reset_index(drop=True)
            split_index = max(int(len(features) * 0.8), 1)
            if split_index >= len(features):
                split_index = len(features) - 1
            X_train = features.iloc[:split_index]
            X_test = features.iloc[split_index:]
            y_train = target.iloc[:split_index]
            y_test = target.iloc[split_index:]
        else:
            split_index = max(int(len(features) * 0.8), 1)
            if split_index >= len(features):
                split_index = len(features) - 1
            X_train = features.iloc[:split_index]
            X_test = features.iloc[split_index:]
            y_train = target.iloc[:split_index]
            y_test = target.iloc[split_index:]

        pipeline.fit(X_train, y_train)
        predictions = pipeline.predict(X_test)
        mae = float(mean_absolute_error(y_test, predictions))
        rmse = float(mean_squared_error(y_test, predictions) ** 0.5)
        r2 = float(r2_score(y_test, predictions)) if len(y_test) > 1 else 0.0

        model_path = os.path.join(self.model_path, model_filename)
        metadata_path = os.path.join(self.model_path, metadata_filename)
        joblib.dump(pipeline, model_path)

        metadata = {
            "model_name": model_name,
            "model_type": "regression",
            "model_version": "2.0.0",
            "training_date": datetime.now().isoformat(),
            "dataset_size": int(len(features)),
            "feature_columns": list(features.columns),
            "performance_metrics": {
                "mae": round(mae, 6),
                "rmse": round(rmse, 6),
                "r2": round(r2, 6),
            },
            "feature_importance": self._extract_feature_importance(pipeline),
            "training_data_source": TRAINING_DATASET_FILENAME,
        }
        with open(metadata_path, "w", encoding="utf-8") as file_handle:
            json.dump(metadata, file_handle, indent=2)

        return {
            "success": True,
            "model_path": model_path,
            "metadata_path": metadata_path,
            "metrics": metadata["performance_metrics"],
        }

    def train_price_model(self, df: pd.DataFrame) -> Dict[str, Any]:
        sorted_df = df.sort_values("Travel Date").reset_index(drop=True)
        features, target, categorical_columns, numeric_columns = self._prepare_price_data(sorted_df)
        return self._train_regressor(
            model_name="route_fare_baseline_model",
            features=features,
            target=target,
            categorical_columns=categorical_columns,
            numeric_columns=numeric_columns,
            model_filename=PRICE_MODEL_FILENAME,
            metadata_filename=PRICE_METADATA_FILENAME,
            split_dates=sorted_df["Travel Date"],
        )

    def train_demand_model(self, df: pd.DataFrame) -> Dict[str, Any]:
        (
            features,
            target,
            categorical_columns,
            numeric_columns,
            split_dates,
            profiles,
        ) = self._prepare_demand_data(df)

        result = self._train_regressor(
            model_name="route_demand_forecast_model",
            features=features,
            target=target,
            categorical_columns=categorical_columns,
            numeric_columns=numeric_columns,
            model_filename=DEMAND_MODEL_FILENAME,
            metadata_filename=DEMAND_METADATA_FILENAME,
            split_dates=split_dates,
        )

        profile_path = os.path.join(self.model_path, DEMAND_PROFILE_FILENAME)
        with open(profile_path, "w", encoding="utf-8") as file_handle:
            json.dump(profiles, file_handle, indent=2)
        result["profile_path"] = profile_path
        return result

    def train_fraud_model(self, df: pd.DataFrame) -> Dict[str, Any]:
        features, categorical_columns, numeric_columns = self._prepare_fraud_data(df)
        original_size = len(features)
        if original_size > 150000:
            features = features.sample(n=150000, random_state=42).reset_index(drop=True)
        preprocessor = self._create_preprocessor(categorical_columns, numeric_columns)
        pipeline = Pipeline(
            steps=[
                ("preprocessor", preprocessor),
                (
                    "model",
                    IsolationForest(
                        contamination=0.03,
                        random_state=42,
                        n_estimators=120,
                    ),
                ),
            ]
        )
        pipeline.fit(features)
        decisions = pipeline.decision_function(features)
        predictions = pipeline.predict(features)
        anomaly_rate = float((predictions == -1).mean())

        model_path = os.path.join(self.model_path, FRAUD_MODEL_FILENAME)
        metadata_path = os.path.join(self.model_path, FRAUD_METADATA_FILENAME)
        joblib.dump(pipeline, model_path)

        metadata = {
            "model_name": "booking_anomaly_detector",
            "model_type": "anomaly_detection",
            "model_version": "2.0.0",
            "training_date": datetime.now().isoformat(),
            "dataset_size": int(len(features)),
            "source_dataset_size": int(original_size),
            "feature_columns": list(features.columns),
            "performance_metrics": {
                "estimated_anomaly_rate": round(anomaly_rate, 6),
                "decision_score_min": round(float(np.min(decisions)), 6),
                "decision_score_median": round(float(np.median(decisions)), 6),
                "decision_score_max": round(float(np.max(decisions)), 6),
            },
            "feature_importance": {},
            "training_data_source": TRAINING_DATASET_FILENAME,
            "notes": "Unsupervised anomaly detection trained on real route-fare patterns only.",
        }
        with open(metadata_path, "w", encoding="utf-8") as file_handle:
            json.dump(metadata, file_handle, indent=2)

        return {
            "success": True,
            "model_path": model_path,
            "metadata_path": metadata_path,
            "metrics": metadata["performance_metrics"],
        }

    def run_retraining_pipeline(self) -> Dict[str, Any]:
        """Run the full retraining flow and refresh the live loader."""
        os.makedirs(self.model_path, exist_ok=True)
        results: Dict[str, Any] = {
            "start_time": datetime.now().isoformat(),
            "status": "running",
            "steps": {},
        }

        try:
            dataset = self.load_dataset()
            results["steps"]["dataset"] = {
                "status": "completed",
                "rows": int(len(dataset)),
                "date_range": {
                    "start": dataset["Travel Date"].min().strftime(DATE_FORMAT),
                    "end": dataset["Travel Date"].max().strftime(DATE_FORMAT),
                },
            }

            demand_result = self.train_demand_model(dataset)
            results["steps"]["demand_model_training"] = demand_result

            price_result = self.train_price_model(dataset)
            results["steps"]["price_model_training"] = price_result

            fraud_result = self.train_fraud_model(dataset)
            results["steps"]["fraud_model_training"] = fraud_result

            results["status"] = "completed"
            results["end_time"] = datetime.now().isoformat()

            self._log_retraining(results)

            try:
                from .ml_service import ml_loader

                ml_loader.load_models(force_reload=True)
            except Exception as exc:
                logger.warning("Models retrained but live reload failed: %s", exc)

            return results
        except Exception as exc:
            logger.error("Error in retraining pipeline: %s", exc)
            results["status"] = "failed"
            results["error"] = str(exc)
            results["end_time"] = datetime.now().isoformat()
            self._log_retraining(results)
            return results

    def _log_retraining(self, results: Dict[str, Any]) -> None:
        """Append retraining results to the persistent log."""
        os.makedirs(self.model_path, exist_ok=True)
        log_path = os.path.join(self.model_path, RETRAINING_LOG_FILENAME)
        history = []
        if os.path.exists(log_path):
            try:
                with open(log_path, "r", encoding="utf-8") as file_handle:
                    history = json.load(file_handle)
            except Exception:
                history = []

        history.append(results)
        history = history[-25:]
        with open(log_path, "w", encoding="utf-8") as file_handle:
            json.dump(history, file_handle, indent=2)


ml_retrainer = MLModelRetrainer()
