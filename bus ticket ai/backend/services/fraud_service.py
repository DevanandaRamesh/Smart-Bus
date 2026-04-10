from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from django.db.models import Avg, Count, Q
from django.utils import timezone
from core.models import User, Booking, FraudAlert
from .ml_service import ml_loader
import logging

logger = logging.getLogger(__name__)


class FraudDetectionService:
    """Service for fraud detection with ML integration"""

    def __init__(self):
        self.ml_loader = ml_loader

    def analyze_booking(
        self,
        booking_data: Dict[str, Any],
        user: Optional[User] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Analyze booking for fraud"""
        try:
            # Prepare features for fraud detection
            features = self._prepare_fraud_features(booking_data, user, ip_address)

            # Get ML prediction
            fraud_result = self.ml_loader.detect_fraud(features)

            # Apply additional rule-based checks
            rule_based_alerts = self._apply_fraud_rules(booking_data, user, ip_address)

            # Combine results
            final_risk_score = self._calculate_final_risk_score(
                fraud_result, rule_based_alerts
            )

            # Determine if action is needed
            action_required = self._determine_action_required(
                final_risk_score, fraud_result
            )

            # Create fraud alert if needed
            if action_required["requires_alert"]:
                self._create_fraud_alert(
                    booking_data,
                    user,
                    fraud_result,
                    rule_based_alerts,
                    ip_address,
                    user_agent,
                    final_risk_score,
                )

            return {
                "is_fraud": fraud_result["is_fraud"] or final_risk_score > 70,
                "risk_score": final_risk_score,
                "ml_prediction": fraud_result,
                "rule_based_alerts": rule_based_alerts,
                "action_required": action_required,
                "recommendations": self._get_combined_recommendations(
                    fraud_result, rule_based_alerts
                ),
                "analysis_timestamp": timezone.now().isoformat(),
            }

        except Exception as e:
            logger.error(f"Error in fraud analysis: {str(e)}")
            return {
                "is_fraud": False,
                "risk_score": 0,
                "error": str(e),
                "ml_prediction": None,
                "rule_based_alerts": [],
                "action_required": {"requires_action": False, "action_type": "none"},
                "recommendations": [],
            }

    def _prepare_fraud_features(
        self,
        booking_data: Dict[str, Any],
        user: Optional[User],
        ip_address: Optional[str],
    ) -> Dict[str, Any]:
        """Prepare features for fraud detection model"""
        features = {
            "agency": booking_data.get("agency", "Unknown"),
            "source": booking_data.get("source", ""),
            "destination": booking_data.get("destination", ""),
            "bus_type": booking_data.get("bus_type", "AC Seater"),
            "fare_price": float(booking_data.get("fare_price", 0)),
            "duration": float(booking_data.get("duration", 0)),
            "total_seats": int(booking_data.get("total_seats", 0)),
            "occupancy_rate": float(booking_data.get("occupancy_rate", 0)),
            "days_until_travel": int(booking_data.get("days_until_travel", 0)),
            "is_peak_season": int(booking_data.get("is_peak_season", 0)),
            "is_weekend": int(booking_data.get("is_weekend", 0)),
            "bus_comfort_level": int(booking_data.get("bus_comfort_level", 1)),
            "route_frequency": int(booking_data.get("route_frequency", 1)),
        }

        # Add user-specific features
        if user:
            user_features = self._get_user_fraud_features(user)
            features.update(user_features)

        # Add calculated features
        calculated_features = self._calculate_fraud_features(
            booking_data, user, ip_address
        )
        features.update(calculated_features)

        return features

    def _get_user_fraud_features(self, user: User) -> Dict[str, Any]:
        """Get user-specific fraud features"""
        now = timezone.now()
        recent_bookings = Booking.objects.filter(
            user=user, booking_time__gte=now - timedelta(hours=24)
        )

        return {
            "user_account_age_days": (now.date() - user.date_joined.date()).days
            if user.date_joined
            else 0,
            "user_total_bookings": Booking.objects.filter(user=user).count(),
            "user_recent_bookings_24h": recent_bookings.count(),
            "user_is_verified": int(user.is_verified),
            "user_has_profile_pic": int(bool(user.profile_picture)),
        }

    def _calculate_fraud_features(
        self,
        booking_data: Dict[str, Any],
        user: Optional[User],
        ip_address: Optional[str],
    ) -> Dict[str, Any]:
        """Calculate additional fraud features"""
        features = {}

        # Price anomaly score
        features["price_anomaly_score"] = self._calculate_price_anomaly(booking_data)

        # Booking pattern score
        features["booking_pattern_score"] = self._calculate_booking_pattern_score(
            booking_data, user
        )

        # Urgency factor
        days_until_travel = booking_data.get("days_until_travel", 0)
        features["urgency_factor"] = 1 / (1 + max(days_until_travel, 0) / 30)

        # Seat selection anomaly
        features["seat_selection_anomaly"] = self._calculate_seat_anomaly(booking_data)

        return features

    def _calculate_price_anomaly(self, booking_data: Dict[str, Any]) -> float:
        """Calculate price anomaly score"""
        try:
            fare_price = booking_data.get("fare_price", 0)
            duration = booking_data.get("duration", 1)

            # Calculate price per hour
            price_per_hour = fare_price / duration if duration > 0 else 0

            # Anomaly if price per hour is unusually high or low
            if price_per_hour > 1000:  # Very high price per hour
                return min((price_per_hour - 1000) / 100, 3.0)
            elif price_per_hour < 100:  # Very low price per hour
                return min((100 - price_per_hour) / 100, 3.0)

            return 0.0

        except Exception:
            return 0.0

    def _calculate_booking_pattern_score(
        self, booking_data: Dict[str, Any], user: Optional[User]
    ) -> float:
        """Calculate booking pattern anomaly score"""
        score = 0.0

        if not user:
            return score

        try:
            # Check for multiple bookings in short time
            recent_time = timezone.now() - timedelta(minutes=5)
            recent_bookings = Booking.objects.filter(
                user=user, booking_time__gte=recent_time
            ).count()

            if recent_bookings > 3:
                score += 0.5
            elif recent_bookings > 1:
                score += 0.2

            # Check for bulk seat selection
            seat_count = len(booking_data.get("seat_numbers", []))
            if seat_count > 6:
                score += 0.3
            elif seat_count > 3:
                score += 0.1

            # Check for unusual timing
            current_hour = timezone.now().hour
            if current_hour >= 2 and current_hour <= 5:  # Unusual booking hours
                score += 0.2

            return min(score, 1.0)

        except Exception:
            return 0.0

    def _calculate_seat_anomaly(self, booking_data: Dict[str, Any]) -> float:
        """Calculate seat selection anomaly score"""
        seat_numbers = booking_data.get("seat_numbers", [])

        if not seat_numbers:
            return 0.0

        # Check for consecutive seat selection (might indicate automated booking)
        if len(seat_numbers) > 2:
            seats_sorted = sorted([int(s) for s in seat_numbers if s.isdigit()])
            consecutive_count = 1
            max_consecutive = 1

            for i in range(1, len(seats_sorted)):
                if seats_sorted[i] == seats_sorted[i - 1] + 1:
                    consecutive_count += 1
                    max_consecutive = max(max_consecutive, consecutive_count)
                else:
                    consecutive_count = 1

            if max_consecutive > len(seat_numbers) * 0.8:
                return 0.5

        return 0.0

    def _apply_fraud_rules(
        self,
        booking_data: Dict[str, Any],
        user: Optional[User],
        ip_address: Optional[str],
    ) -> List[Dict[str, Any]]:
        """Apply rule-based fraud detection"""
        alerts = []

        # Rule 1: Multiple bookings from same IP
        if ip_address:
            recent_ip_bookings = Booking.objects.filter(
                booking_time__gte=timezone.now() - timedelta(hours=1)
            ).count()

            if recent_ip_bookings > 10:
                alerts.append(
                    {
                        "type": "bulk_booking",
                        "severity": "high",
                        "description": f"Multiple bookings from IP {ip_address}",
                        "risk_score": 30,
                    }
                )

        # Rule 2: New user with large booking
        if user:
            account_age = (timezone.now() - user.date_joined).days
            booking_amount = booking_data.get("fare_price", 0)

            if account_age < 1 and booking_amount > 5000:
                alerts.append(
                    {
                        "type": "suspicious_pattern",
                        "severity": "medium",
                        "description": "New user making large booking",
                        "risk_score": 25,
                    }
                )

        # Rule 3: Unusual route selection
        source = booking_data.get("source", "")
        destination = booking_data.get("destination", "")

        if source and destination:
            # Check if this is a rarely booked route
            route_bookings = Booking.objects.filter(
                schedule__bus__route__source=source,
                schedule__bus__route__destination=destination,
            ).count()

            if route_bookings < 5:  # Very few bookings on this route
                alerts.append(
                    {
                        "type": "suspicious_pattern",
                        "severity": "low",
                        "description": f"Rarely booked route: {source} to {destination}",
                        "risk_score": 15,
                    }
                )

        return alerts

    def _calculate_final_risk_score(
        self, ml_result: Dict[str, Any], rule_alerts: List[Dict[str, Any]]
    ) -> float:
        """Calculate final risk score combining ML and rules"""
        base_score = ml_result.get("risk_score", 0)

        # Add rule-based scores
        rule_score = sum(alert.get("risk_score", 0) for alert in rule_alerts)

        # Weighted combination (70% ML, 30% rules)
        final_score = (base_score * 0.7) + (rule_score * 0.3)

        return min(final_score, 100)  # Cap at 100

    def _determine_action_required(
        self, risk_score: float, ml_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Determine what action is required based on risk score"""
        if risk_score >= 80:
            return {
                "requires_action": True,
                "requires_alert": True,
                "action_type": "block",
                "description": "High risk - Block transaction and require manual review",
            }
        elif risk_score >= 60:
            return {
                "requires_action": True,
                "requires_alert": True,
                "action_type": "verify",
                "description": "Medium-high risk - Require additional verification",
            }
        elif risk_score >= 40:
            return {
                "requires_action": True,
                "requires_alert": True,
                "action_type": "monitor",
                "description": "Medium risk - Monitor transaction",
            }
        else:
            return {
                "requires_action": False,
                "requires_alert": False,
                "action_type": "none",
                "description": "Low risk - Proceed normally",
            }

    def _create_fraud_alert(
        self,
        booking_data: Dict[str, Any],
        user: Optional[User],
        ml_result: Dict[str, Any],
        rule_alerts: List[Dict[str, Any]],
        ip_address: Optional[str],
        user_agent: Optional[str],
        risk_score: float,
    ):
        """Create fraud alert in database"""
        try:
            # Determine alert type and severity
            alert_type = "suspicious_pattern"
            if ml_result.get("is_fraud"):
                alert_type = "bulk_booking" if rule_alerts else "suspicious_pattern"

            severity = "low"
            if risk_score >= 80:
                severity = "critical"
            elif risk_score >= 60:
                severity = "high"
            elif risk_score >= 40:
                severity = "medium"

            # Create description
            description = f"Fraud risk score: {risk_score:.1f}. "
            if ml_result.get("reasons"):
                description += f"ML reasons: {', '.join(ml_result['reasons'])}. "
            if rule_alerts:
                rule_descriptions = [alert["description"] for alert in rule_alerts]
                description += f"Rule alerts: {', '.join(rule_descriptions)}."

            FraudAlert.objects.create(
                user=user,
                alert_type=alert_type,
                severity=severity,
                risk_score=risk_score,
                description=description,
                ip_address=ip_address,
                user_agent=user_agent or "",
            )

            logger.info(
                f"Fraud alert created: {alert_type} - {severity} - Risk: {risk_score}"
            )

        except Exception as e:
            logger.error(f"Error creating fraud alert: {str(e)}")

    def _get_combined_recommendations(
        self, ml_result: Dict[str, Any], rule_alerts: List[Dict[str, Any]]
    ) -> List[str]:
        """Get combined recommendations from ML and rules"""
        recommendations = []

        # Add ML recommendations
        if ml_result.get("recommendations"):
            recommendations.extend(ml_result["recommendations"])

        # Add rule-based recommendations
        for alert in rule_alerts:
            severity = alert.get("severity", "low")
            if severity == "high":
                recommendations.append("Manual review required")
            elif severity == "medium":
                recommendations.append("Enhanced monitoring recommended")

        # Remove duplicates
        return list(set(recommendations))

    def get_fraud_statistics(self, days: int = 30) -> Dict[str, Any]:
        """Get fraud detection statistics"""
        try:
            start_date = timezone.now() - timedelta(days=days)

            alerts = FraudAlert.objects.filter(created_at__gte=start_date)

            total_alerts = alerts.count()
            resolved_alerts = alerts.filter(is_resolved=True).count()

            # By severity
            severity_counts = {}
            for severity in ["low", "medium", "high", "critical"]:
                severity_counts[severity] = alerts.filter(severity=severity).count()

            # By type
            type_counts = {}
            for alert_type in [
                "suspicious_pattern",
                "bulk_booking",
                "price_anomaly",
                "ip_mismatch",
            ]:
                type_counts[alert_type] = alerts.filter(alert_type=alert_type).count()

            # Average risk score
            avg_risk_score = (
                alerts.aggregate(avg_score=Avg("risk_score"))["avg_score"] or 0
            )

            return {
                "period_days": days,
                "total_alerts": total_alerts,
                "resolved_alerts": resolved_alerts,
                "resolution_rate": (resolved_alerts / total_alerts * 100)
                if total_alerts > 0
                else 0,
                "severity_distribution": severity_counts,
                "type_distribution": type_counts,
                "average_risk_score": float(avg_risk_score),
                "alerts_per_day": total_alerts / days,
            }

        except Exception as e:
            logger.error(f"Error getting fraud statistics: {str(e)}")
            return {}

    def resolve_fraud_alert(
        self, alert_id: str, resolved_by: User, resolution_notes: str
    ) -> bool:
        """Resolve a fraud alert"""
        try:
            alert = FraudAlert.objects.get(id=alert_id)
            alert.is_resolved = True
            alert.resolved_by = resolved_by
            alert.resolution_notes = resolution_notes
            alert.resolved_at = timezone.now()
            alert.save()

            logger.info(f"Fraud alert {alert_id} resolved by {resolved_by.email}")
            return True

        except Exception as e:
            logger.error(f"Error resolving fraud alert: {str(e)}")
            return False
