import json
import logging
import os
import time
from datetime import date, datetime, timedelta
from typing import Any, Dict, Optional

from django.conf import settings

from .ml_artifacts import (
    DEMAND_METADATA_FILENAME,
    DEMAND_MODEL_FILENAME,
    DEMAND_PROFILE_FILENAME,
    FRAUD_METADATA_FILENAME,
    FRAUD_MODEL_FILENAME,
    PRICE_METADATA_FILENAME,
    PRICE_MODEL_FILENAME,
    is_peak_season,
    parse_travel_date,
    route_key,
)

logger = logging.getLogger(__name__)


class MLModelLoader:
    """Lazy-loading service for the compliant ML models."""

    def __init__(self):
        self.model_path = settings.ML_MODEL_PATH
        self.price_model = None
        self.demand_model = None
        self.fraud_model = None

        self.price_metadata: Dict[str, Any] = {}
        self.demand_metadata: Dict[str, Any] = {}
        self.fraud_metadata: Dict[str, Any] = {}
        self.demand_profile: Dict[str, Any] = {}

        self.price_preprocessor = None
        self.fraud_preprocessor = None
        self.models_loaded = False

    def _load_json(self, filename: str) -> Dict[str, Any]:
        path = os.path.join(self.model_path, filename)
        if not os.path.exists(path):
            return {}
        with open(path, "r", encoding="utf-8") as file_handle:
            return json.load(file_handle)

    def _load_pickle(self, filename: str):
        path = os.path.join(self.model_path, filename)
        if not os.path.exists(path):
            return None
        try:
            import joblib
            model = joblib.load(path)
            return self._patch_model(model)
        except Exception as exc:
            logger.warning("Unable to load model artifact %s: %s", path, exc)
            return None

    def _patch_model(self, model: Any) -> Any:
        """Patch models to handle scikit-learn version mismatches (e.g. SimpleImputer _fill_dtype)."""
        if model is None:
            return None
        
        try:
            from sklearn.impute import SimpleImputer
            from sklearn.pipeline import Pipeline
            from sklearn.compose import ColumnTransformer

            def patch_imputer(obj):
                if isinstance(obj, SimpleImputer):
                    if not hasattr(obj, "_fill_dtype"):
                        try:
                            if hasattr(obj, "statistics_"):
                                setattr(obj, "_fill_dtype", obj.statistics_.dtype)
                                if not hasattr(obj, "_fit_dtype"):
                                    setattr(obj, "_fit_dtype", obj.statistics_.dtype)
                            else:
                                setattr(obj, "_fill_dtype", None)
                        except Exception:
                            pass
                    if not hasattr(obj, "keep_empty_features"):
                        try:
                            setattr(obj, "keep_empty_features", False)
                        except Exception:
                            pass
                elif isinstance(obj, Pipeline):
                    for _, step in getattr(obj, "steps", []):
                        patch_imputer(step)
                elif isinstance(obj, ColumnTransformer):
                    transformers = getattr(obj, "transformers_", None)
                    if transformers is None:
                        transformers = getattr(obj, "transformers", [])
                    for item in transformers:
                        if isinstance(item, tuple) and len(item) >= 2:
                            patch_imputer(item[1])

            patch_imputer(model)
                    
        except Exception as e:
            logger.debug("Failed to patch model: %s", e)
        
        return model

    def _is_supported_metadata(self, metadata: Dict[str, Any]) -> bool:
        version = str(metadata.get("model_version", "") or "")
        return version.startswith("2.")

    def load_models(self, force_reload: bool = False) -> None:
        """Load model artifacts only when they are first needed."""
        if self.models_loaded and not force_reload:
            return

        self.price_metadata = self._load_json(PRICE_METADATA_FILENAME)
        self.demand_metadata = self._load_json(DEMAND_METADATA_FILENAME)
        self.fraud_metadata = self._load_json(FRAUD_METADATA_FILENAME)
        self.demand_profile = self._load_json(DEMAND_PROFILE_FILENAME)

        self.price_model = (
            self._load_pickle(PRICE_MODEL_FILENAME)
            if self._is_supported_metadata(self.price_metadata)
            else None
        )
        self.demand_model = (
            self._load_pickle(DEMAND_MODEL_FILENAME)
            if self._is_supported_metadata(self.demand_metadata)
            else None
        )
        self.fraud_model = (
            self._load_pickle(FRAUD_MODEL_FILENAME)
            if self._is_supported_metadata(self.fraud_metadata)
            else None
        )

        self.models_loaded = True

    def get_model_metadata(self) -> Dict[str, Dict[str, Any]]:
        """Expose loaded metadata for dashboards and analytics."""
        self.load_models()
        return {
            "price_model": self.price_metadata,
            "demand_model": self.demand_metadata,
            "fraud_model": self.fraud_metadata,
        }

    def predict_demand(
        self, source: str, destination: str, travel_date: Optional[Any] = None
    ) -> Dict[str, Any]:
        """Forecast route demand using real historical route-date patterns only."""
        self.load_models()
        prepared = self._prepare_demand_features(source, destination, travel_date)
        demand_features = prepared["features"]
        route_stats = prepared["route_stats"]
        coverage = prepared["coverage"]

        if self.demand_model is not None:
            predicted_demand = float(self.demand_model.predict(demand_features)[0])
            model_used = "ml_model"
        else:
            predicted_demand = float(route_stats["route_avg_demand"])
            model_used = "historical_profile"

        predicted_demand = max(predicted_demand, 0.0)
        baseline = max(route_stats["route_avg_demand"], 1.0)
        demand_ratio = predicted_demand / baseline

        if demand_ratio >= 1.35:
            demand_level = "Very_High"
        elif demand_ratio >= 1.1:
            demand_level = "High"
        elif demand_ratio >= 0.85:
            demand_level = "Medium"
        else:
            demand_level = "Low"

        confidence = self._coverage_confidence(coverage, model_used == "ml_model")
        return {
            "predicted_demand": round(predicted_demand, 4),
            "route_average_demand": round(route_stats["route_avg_demand"], 4),
            "demand_ratio": round(demand_ratio, 4),
            "demand_level": demand_level,
            "travel_date": prepared["travel_date"].isoformat(),
            "coverage": coverage,
            "confidence": confidence,
            "model_used": model_used,
        }

    def predict_price(self, features: Dict[str, Any]) -> Dict[str, Any]:
        """Predict dynamic ticket price using the fare model plus live demand signals."""
        start_time = time.time()

        try:
            self.load_models()
            travel_date = self._resolve_travel_date(features)
            demand_result = self.predict_demand(
                source=features.get("source", ""),
                destination=features.get("destination", ""),
                travel_date=travel_date,
            )

            base_features = self._prepare_price_features(features, travel_date)
            if self.price_model is not None:
                predicted_price = float(self.price_model.predict(base_features)[0])
                model_used = "ml_model"
            else:
                predicted_price = float(features.get("base_fare", 0) or 0)
                model_used = "baseline_fallback"

            dynamic_price = self._apply_dynamic_pricing(
                predicted_price, features, demand_result, travel_date
            )
            discount_info = self._calculate_discount(
                dynamic_price, features, demand_result, travel_date
            )
            final_price = max(discount_info["final_price"], 100.0)
            confidence = self._coverage_confidence(
                demand_result["coverage"], self.price_model is not None
            )

            result = {
                "predicted_price": round(predicted_price, 2),
                "final_price": round(final_price, 2),
                "confidence": confidence,
                "model_used": model_used,
                "demand_level": demand_result["demand_level"],
                "discount_applied": discount_info,
                "demand_forecast": demand_result,
            }
            self._log_prediction(
                "price_prediction",
                features,
                result,
                time.time() - start_time,
                success=True,
            )
            return result
        except Exception as exc:
            logger.error("Error in price prediction: %s", exc)
            result = self._rule_based_pricing(features)
            self._log_prediction(
                "price_prediction",
                features,
                result,
                time.time() - start_time,
                success=False,
                error=str(exc),
            )
            return result

    def detect_fraud(self, features: Dict[str, Any]) -> Dict[str, Any]:
        """Detect suspicious bookings using an anomaly model plus live booking behavior."""
        start_time = time.time()

        try:
            self.load_models()
            anomaly_input = self._prepare_fraud_features(features)
            anomaly_score = 0.0
            model_used = "rule_based"

            if self.fraud_model is not None:
                raw_decision = float(self.fraud_model.decision_function(anomaly_input)[0])
                anomaly_score = self._normalize_anomaly_score(raw_decision)
                model_used = "anomaly_model"

            booking_pattern_score = float(features.get("booking_pattern_score", 0.0) or 0.0)
            price_anomaly_score = float(features.get("price_anomaly_score", 0.0) or 0.0)
            seat_anomaly_score = float(features.get("seat_selection_anomaly", 0.0) or 0.0)
            recent_booking_signal = min(
                float(features.get("user_recent_bookings_24h", 0) or 0) / 8.0,
                1.0,
            )

            risk_score = min(
                (
                    anomaly_score * 50.0
                    + min(price_anomaly_score / 3.0, 1.0) * 20.0
                    + booking_pattern_score * 20.0
                    + seat_anomaly_score * 5.0
                    + recent_booking_signal * 5.0
                ),
                100.0,
            )

            reasons = self._fraud_reasons(
                anomaly_score,
                price_anomaly_score,
                booking_pattern_score,
                seat_anomaly_score,
                recent_booking_signal,
            )
            alert_level = self._determine_alert_level(risk_score)
            result = {
                "is_fraud": risk_score >= 65.0,
                "fraud_probability": round(risk_score / 100.0, 4),
                "risk_score": round(risk_score, 2),
                "confidence": self._coverage_confidence({"exact_route": True}, self.fraud_model is not None),
                "model_used": model_used,
                "alert_level": alert_level,
                "recommendations": self._get_fraud_recommendations(alert_level),
                "reasons": reasons,
            }

            self._log_prediction(
                "fraud_detection",
                features,
                result,
                time.time() - start_time,
                success=True,
            )
            return result
        except Exception as exc:
            logger.error("Error in fraud detection: %s", exc)
            result = self._rule_based_fraud_detection(features)
            self._log_prediction(
                "fraud_detection",
                features,
                result,
                time.time() - start_time,
                success=False,
                error=str(exc),
            )
            return result

    def _resolve_travel_date(self, features: Dict[str, Any]) -> date:
        raw_date = (
            features.get("travel_date")
            or features.get("Travel Date")
            or features.get("departure_date")
        )
        if raw_date:
            return parse_travel_date(raw_date)

        month = features.get("travel_month")
        day_of_week = features.get("travel_day_of_week")
        today = datetime.utcnow().date()
        if month is None:
            return today

        candidate = date(today.year, int(month), 1)
        if day_of_week is None:
            return candidate

        while candidate.weekday() != int(day_of_week):
            candidate += timedelta(days=1)
        return candidate

    def _prepare_demand_features(
        self, source: str, destination: str, travel_date: Optional[Any]
    ) -> Dict[str, Any]:
        travel_day = parse_travel_date(travel_date)
        month = travel_day.month
        weekday = travel_day.weekday()
        key = route_key(source, destination)
        profiles = self.demand_profile or {}
        global_profile = profiles.get(
            "global",
            {
                "avg_daily_demand": 1.0,
                "avg_fare": 0.0,
                "avg_duration": 0.0,
                "avg_seat_supply": 0.0,
                "agency_count": 1.0,
            },
        )
        route_stats = profiles.get("routes", {}).get(key, {})
        exact_route = bool(route_stats)

        route_avg_demand = float(route_stats.get("avg_daily_demand", global_profile["avg_daily_demand"]))
        route_month_avg = float(
            profiles.get("route_month", {}).get(
                f"{key}|||{month}",
                route_avg_demand,
            )
        )
        route_weekday_avg = float(
            profiles.get("route_weekday", {}).get(
                f"{key}|||{weekday}",
                route_avg_demand,
            )
        )

        import pandas as pd
        features = pd.DataFrame(
            [
                {
                    "Source": source,
                    "Destination": destination,
                    "Travel_Month": month,
                    "Travel_DayOfWeek": weekday,
                    "Is_Weekend": int(weekday >= 5),
                    "Is_Peak_Season": is_peak_season(month),
                    "Route_Avg_Demand": route_avg_demand,
                    "Route_Month_Avg_Demand": route_month_avg,
                    "Route_Weekday_Avg_Demand": route_weekday_avg,
                    "Route_Avg_Fare": float(route_stats.get("avg_fare", global_profile["avg_fare"])),
                    "Route_Avg_Duration": float(
                        route_stats.get("avg_duration", global_profile["avg_duration"])
                    ),
                    "Route_Avg_Seat_Supply": float(
                        route_stats.get("avg_seat_supply", global_profile["avg_seat_supply"])
                    ),
                    "Route_Agency_Count": float(
                        route_stats.get("agency_count", global_profile["agency_count"])
                    ),
                }
            ]
        )

        return {
            "features": features,
            "travel_date": travel_day,
            "route_stats": {
                "route_avg_demand": route_avg_demand,
            },
            "coverage": {
                "exact_route": exact_route,
                "exact_month_pattern": f"{key}|||{month}" in profiles.get("route_month", {}),
                "exact_weekday_pattern": f"{key}|||{weekday}" in profiles.get("route_weekday", {}),
            },
        }

    def _prepare_price_features(
        self, features: Dict[str, Any], travel_date: date
    ) -> Any:
        travel_month = int(features.get("travel_month", travel_date.month))
        travel_day_of_week = int(features.get("travel_day_of_week", travel_date.weekday()))
        duration = float(features.get("duration", 0.0) or 0.0)
        total_seats = int(features.get("total_seats", 0) or 0)
        import pandas as pd
        return pd.DataFrame(
            [
                {
                    "Agency": features.get("agency", "Unknown"),
                    "Source": features.get("source", ""),
                    "Destination": features.get("destination", ""),
                    "Bus Type": features.get("bus_type", "Unknown"),
                    "Total Seats": total_seats,
                    "Duration (hours)": duration,
                    "Travel_Year": travel_date.year,
                    "Travel_Month": travel_month,
                    "Travel_DayOfWeek": travel_day_of_week,
                    "Is_Weekend": int(features.get("is_weekend", int(travel_day_of_week >= 5))),
                    "Is_Peak_Season": int(
                        features.get("is_peak_season", is_peak_season(travel_month))
                    ),
                }
            ]
        )

    def _prepare_fraud_features(self, features: Dict[str, Any]) -> Any:
        fare_price = float(features.get("fare_price", 0.0) or 0.0)
        duration = float(features.get("duration", 0.0) or 0.0)
        total_seats = int(features.get("total_seats", 0) or 0)
        import pandas as pd
        return pd.DataFrame(
            [
                {
                    "Agency": features.get("agency", "Unknown"),
                    "Source": features.get("source", ""),
                    "Destination": features.get("destination", ""),
                    "Bus Type": features.get("bus_type", "Unknown"),
                    "Fare Price (INR)": fare_price,
                    "Total Seats": total_seats,
                    "Duration (hours)": duration,
                    "Price_Per_Seat": fare_price / total_seats if total_seats else 0.0,
                    "Price_Per_Hour": fare_price / duration if duration else 0.0,
                }
            ]
        )

    def _apply_dynamic_pricing(
        self,
        predicted_price: float,
        features: Dict[str, Any],
        demand_result: Dict[str, Any],
        travel_date: date,
    ) -> float:
        occupancy_rate = float(features.get("occupancy_rate", 0.0) or 0.0)
        days_until_travel = max((travel_date - datetime.utcnow().date()).days, 0)
        is_weekend_flag = int(features.get("is_weekend", int(travel_date.weekday() >= 5)))
        is_peak_flag = int(features.get("is_peak_season", is_peak_season(travel_date.month)))
        festival_multiplier = float(features.get("festival_multiplier", 0.0) or 0.0)
        special_day_multiplier = float(features.get("special_day_multiplier", 0.0) or 0.0)
        group_booking_multiplier = float(features.get("group_booking_multiplier", 0.0) or 0.0)
        route_demand_multiplier = float(features.get("route_demand_multiplier", 0.0) or 0.0)

        multiplier = 1.0
        if occupancy_rate >= 0.9:
            multiplier += 0.18
        elif occupancy_rate >= 0.75:
            multiplier += 0.10
        elif occupancy_rate <= 0.35:
            multiplier -= 0.07

        demand_ratio = float(demand_result.get("demand_ratio", 1.0) or 1.0)
        if demand_ratio >= 1.25:
            multiplier += min((demand_ratio - 1.25) * 0.25, 0.15)
        elif demand_ratio <= 0.8:
            multiplier -= min((0.8 - demand_ratio) * 0.2, 0.08)

        if is_weekend_flag:
            multiplier += 0.04
        if is_peak_flag:
            multiplier += 0.08
        if festival_multiplier > 0:
            multiplier += festival_multiplier
        if special_day_multiplier > 0:
            multiplier += special_day_multiplier
        if group_booking_multiplier > 0:
            multiplier += group_booking_multiplier
        if route_demand_multiplier > 0:
            multiplier += route_demand_multiplier
        if days_until_travel <= 2:
            multiplier += 0.10
        elif days_until_travel >= 21 and occupancy_rate < 0.5:
            multiplier -= 0.05

        return max(predicted_price * multiplier, 100.0)

    def _calculate_discount(
        self,
        dynamic_price: float,
        features: Dict[str, Any],
        demand_result: Dict[str, Any],
        travel_date: date,
    ) -> Dict[str, Any]:
        occupancy_rate = float(features.get("occupancy_rate", 0.0) or 0.0)
        days_until_travel = max((travel_date - datetime.utcnow().date()).days, 0)
        demand_ratio = float(demand_result.get("demand_ratio", 1.0) or 1.0)
        is_special_pricing_day = bool(
            features.get("is_festival_day") or features.get("is_special_day")
        )

        discounts = []
        total_rate = 0.0

        if occupancy_rate < 0.4 and days_until_travel <= 2 and not is_special_pricing_day:
            discounts.append({"type": "Last-Minute Inventory Clearance", "percentage": 15.0})
            total_rate += 0.15
        elif occupancy_rate < 0.55 and days_until_travel <= 5 and not is_special_pricing_day:
            discounts.append({"type": "Low Occupancy Recovery", "percentage": 10.0})
            total_rate += 0.10

        if demand_ratio < 0.85 and days_until_travel >= 7 and not is_special_pricing_day:
            discounts.append({"type": "Low Demand Route Offer", "percentage": 5.0})
            total_rate += 0.05

        if bool(features.get("has_membership_discount", False)):
            membership_rate = float(features.get("membership_discount_rate", 0.0) or 0.0)
            if membership_rate > 0:
                discounts.append(
                    {
                        "type": "Membership Benefit",
                        "percentage": round(membership_rate * 100, 2),
                    }
                )
                total_rate += membership_rate

        total_rate = min(total_rate, 0.30)
        discount_amount = dynamic_price * total_rate
        final_price = dynamic_price - discount_amount

        return {
            "discounts": discounts,
            "total_discount": round(discount_amount, 2),
            "discount_rate": round(total_rate, 4),
            "final_price": round(final_price, 2),
        }

    def _normalize_anomaly_score(self, raw_decision: float) -> float:
        metrics = self.fraud_metadata.get("performance_metrics", {})
        lower = float(metrics.get("decision_score_min", -0.25) or -0.25)
        median = float(metrics.get("decision_score_median", 0.0) or 0.0)
        upper = float(metrics.get("decision_score_max", 0.25) or 0.25)
        if upper <= lower:
            return 0.0

        if raw_decision >= median:
            return 0.0
        normalized = (median - raw_decision) / max(median - lower, 1e-6)
        return float(min(max(normalized, 0.0), 1.0))

    def _coverage_confidence(self, coverage: Dict[str, bool], has_model: bool) -> float:
        score = 0.55 if has_model else 0.35
        if coverage.get("exact_route"):
            score += 0.2
        if coverage.get("exact_month_pattern"):
            score += 0.1
        if coverage.get("exact_weekday_pattern"):
            score += 0.1
        return round(min(score, 0.95), 2)

    def _determine_alert_level(self, risk_score: float) -> str:
        if risk_score >= 80:
            return "critical"
        if risk_score >= 60:
            return "high"
        if risk_score >= 40:
            return "medium"
        return "low"

    def _get_fraud_recommendations(self, alert_level: str) -> list[str]:
        if alert_level == "critical":
            return [
                "Block transaction immediately",
                "Require manual verification",
                "Review account and session activity",
            ]
        if alert_level == "high":
            return [
                "Require OTP or identity verification",
                "Limit seats in the current booking",
            ]
        if alert_level == "medium":
            return [
                "Monitor booking closely",
                "Log session for follow-up review",
            ]
        return ["Proceed with standard monitoring"]

    def _fraud_reasons(
        self,
        anomaly_score: float,
        price_anomaly_score: float,
        booking_pattern_score: float,
        seat_anomaly_score: float,
        recent_booking_signal: float,
    ) -> list[str]:
        reasons = []
        if anomaly_score >= 0.5:
            reasons.append("Route-fare pattern looks anomalous versus historical data")
        if price_anomaly_score >= 2.0:
            reasons.append("Quoted fare is unusually far from normal route pricing")
        if booking_pattern_score >= 0.5:
            reasons.append("Booking frequency or seat pattern looks automated")
        if seat_anomaly_score >= 0.4:
            reasons.append("Seat selection pattern is suspiciously sequential")
        if recent_booking_signal >= 0.5:
            reasons.append("Account has a high recent booking volume")
        return reasons

    def _log_prediction(
        self,
        model_type: str,
        features: Dict[str, Any],
        prediction: Any,
        execution_time: float,
        success: bool = True,
        error: Optional[str] = None,
    ) -> None:
        try:
            from .performance_monitor import performance_monitor

            performance_monitor.log_prediction(
                model_type, features, prediction, execution_time, success, error
            )
        except Exception:
            return

    def _rule_based_pricing(self, features: Dict[str, Any]) -> Dict[str, Any]:
        travel_date = self._resolve_travel_date(features)
        demand_result = self.predict_demand(
            source=features.get("source", ""),
            destination=features.get("destination", ""),
            travel_date=travel_date,
        )
        base_price = float(features.get("base_fare", 0.0) or 0.0)
        dynamic_price = self._apply_dynamic_pricing(
            base_price, features, demand_result, travel_date
        )
        discount_info = self._calculate_discount(
            dynamic_price, features, demand_result, travel_date
        )
        return {
            "predicted_price": round(base_price, 2),
            "final_price": round(discount_info["final_price"], 2),
            "confidence": self._coverage_confidence(
                demand_result["coverage"], has_model=False
            ),
            "model_used": "rule_based",
            "demand_level": demand_result["demand_level"],
            "discount_applied": discount_info,
            "demand_forecast": demand_result,
        }

    def _rule_based_fraud_detection(self, features: Dict[str, Any]) -> Dict[str, Any]:
        booking_pattern_score = float(features.get("booking_pattern_score", 0.0) or 0.0)
        price_anomaly_score = float(features.get("price_anomaly_score", 0.0) or 0.0)
        risk_score = min(
            booking_pattern_score * 60.0 + min(price_anomaly_score / 3.0, 1.0) * 40.0,
            100.0,
        )
        alert_level = self._determine_alert_level(risk_score)
        return {
            "is_fraud": risk_score >= 65.0,
            "fraud_probability": round(risk_score / 100.0, 4),
            "risk_score": round(risk_score, 2),
            "confidence": 0.35,
            "model_used": "rule_based",
            "alert_level": alert_level,
            "recommendations": self._get_fraud_recommendations(alert_level),
            "reasons": self._fraud_reasons(
                anomaly_score=0.0,
                price_anomaly_score=price_anomaly_score,
                booking_pattern_score=booking_pattern_score,
                seat_anomaly_score=float(features.get("seat_selection_anomaly", 0.0) or 0.0),
                recent_booking_signal=min(
                    float(features.get("user_recent_bookings_24h", 0) or 0) / 8.0,
                    1.0,
                ),
            ),
        }


ml_loader = MLModelLoader()
