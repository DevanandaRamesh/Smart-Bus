from __future__ import annotations

import logging
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from django.db import DatabaseError, OperationalError, transaction
from django.utils import timezone

from core.models import (
    Booking,
    Bus,
    BusSchedule,
    DynamicPricingSnapshot,
    PeakDay,
    PricingRule,
    Route,
    User,
)
from .calendar_service import calendar_service
from .ml_artifacts import is_peak_season
from .ml_service import ml_loader

logger = logging.getLogger(__name__)


class DynamicPricingService:
    """Calendar-aware pricing service with persisted daily price snapshots."""

    EVENT_ADVANCE_LOOKAHEAD_DAYS = 30
    EVENT_EARLY_WINDOW_DAYS = 7
    EVENT_POST_WINDOW_DAYS = 3
    _schema_warning_cache = set()

    def calculate_dynamic_price(
        self,
        schedule_id: str,
        user: Optional[User] = None,
        pricing_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        try:
            schedule = BusSchedule.objects.select_related(
                "bus",
                "bus__agency",
                "bus__route",
            ).get(id=schedule_id)
            return self._calculate_schedule_price(
                schedule=schedule,
                user=user,
                pricing_context=pricing_context or {},
            )
        except Exception as exc:
            logger.error("Error calculating dynamic price: %s", exc)
            try:
                schedule = BusSchedule.objects.select_related("bus", "bus__route").get(
                    id=schedule_id
                )
                return self._fallback_response(schedule, str(exc))
            except Exception:
                raise

    def get_multiple_prices(
        self,
        schedule_ids: List[str],
        user: Optional[User] = None,
        pricing_context: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        return [
            self.calculate_dynamic_price(
                schedule_id,
                user=user,
                pricing_context=pricing_context,
            )
            for schedule_id in schedule_ids
        ]

    def calculate_dynamic_price_by_event(
        self,
        base_price: float,
        days_to_event: Optional[int],
        event_markup: float = 0.0,
        demand_multiplier: float = 0.0,
        route_popularity_multiplier: float = 0.0,
    ) -> Dict[str, Any]:
        base_price = float(base_price or 0.0)
        event_markup = max(float(event_markup or 0.0), 0.0)
        demand_multiplier = max(float(demand_multiplier or 0.0), 0.0)
        route_popularity_multiplier = max(float(route_popularity_multiplier or 0.0), 0.0)

        if days_to_event is None:
            event_delta = 0.0
            phase = "normal"
        else:
            if days_to_event >= 7:
                event_delta = -min(max(event_markup * 0.35, 0.03), 0.08)
                phase = "pre_event"
            elif 3 <= days_to_event <= 6:
                event_delta = max(event_markup * 0.40, 0.05)
                phase = "pre_event"
            elif 1 <= days_to_event <= 2:
                event_delta = max(event_markup * 0.75, 0.10)
                phase = "pre_event"
            elif days_to_event == 0:
                event_delta = max(event_markup, 0.18)
                phase = "event_day"
            elif days_to_event == -1:
                event_delta = max(event_markup * 0.55, 0.08)
                phase = "post_event"
            elif days_to_event == -2:
                event_delta = max(event_markup * 0.28, 0.04)
                phase = "post_event"
            elif days_to_event == -3:
                event_delta = max(event_markup * 0.10, 0.02)
                phase = "post_event"
            else:
                event_delta = 0.0
                phase = "normal"

        total_multiplier = max(
            1.0 + event_delta + demand_multiplier + route_popularity_multiplier,
            0.75,
        )
        return {
            "dynamic_price": round(base_price * total_multiplier, 2),
            "event_delta": round(event_delta, 4),
            "total_multiplier": round(total_multiplier, 4),
            "phase": phase,
        }

    def sync_special_days(self, start_day: date, end_day: date) -> int:
        synced = 0
        for item in calendar_service.get_special_days(start_day, end_day):
            event_date = item["date"]
            context = item["context"]
            event_name, event_type, multiplier = self._resolve_context_event(context)
            if not event_name:
                continue

            try:
                PeakDay.objects.update_or_create(
                    date=event_date,
                    defaults={
                        "event_name": event_name,
                        "type": "festival" if event_type == "festival" else "holiday",
                        "window_start": event_date - timedelta(days=self.EVENT_EARLY_WINDOW_DAYS),
                        "window_end": event_date + timedelta(days=self.EVENT_POST_WINDOW_DAYS),
                        "source": context.get("source", "calendar_api"),
                        "multiplier_override": Decimal(str(round(1.0 + multiplier, 2))),
                        "metadata": {
                            "holiday_names": context.get("holiday_names", []),
                            "festival_names": context.get("festival_names", []),
                            "special_names": context.get("special_names", []),
                            "long_weekend_names": context.get("long_weekend_names", []),
                        },
                        "is_active": True,
                    },
                )
                synced += 1
            except (OperationalError, DatabaseError) as exc:
                self._warn_schema_once("peak_days", exc)
                return synced
        return synced

    def refresh_daily_price_snapshots(
        self,
        start_day: Optional[date] = None,
        end_day: Optional[date] = None,
    ) -> int:
        start_day = start_day or timezone.localdate()
        end_day = end_day or (start_day + timedelta(days=self.EVENT_ADVANCE_LOOKAHEAD_DAYS))
        self.sync_special_days(start_day, end_day)

        schedules = BusSchedule.objects.select_related(
            "bus",
            "bus__agency",
            "bus__route",
        ).filter(
            is_active=True,
            bus__is_active=True,
            bus__route__is_active=True,
            departure_time__date__gte=start_day,
            departure_time__date__lte=end_day,
        )

        refreshed = 0
        with transaction.atomic():
            for schedule in schedules:
                pricing = self._calculate_schedule_price(schedule, user=None, pricing_context={})
                self._upsert_snapshot(schedule, pricing)
                refreshed += 1
        return refreshed

    def _calculate_schedule_price(
        self,
        schedule: BusSchedule,
        user: Optional[User],
        pricing_context: Dict[str, Any],
    ) -> Dict[str, Any]:
        base_price = float(schedule.base_price or 0.0)
        bus = schedule.bus
        route = bus.route
        travel_date = schedule.departure_time.date()

        features = self._prepare_pricing_features(
            schedule=schedule,
            bus=bus,
            route=route,
            user=user,
            pricing_context=pricing_context,
        )

        ml_result = self._safe_predict_price(features, base_price)
        demand_result = self._safe_predict_demand(
            ml_result=ml_result,
            route=route,
            travel_date=travel_date,
            occupancy_ratio=features["occupancy_ratio"],
        )

        occupancy_multiplier, occupancy_adjustments, occupancy_reasons = self._calculate_occupancy_adjustment(
            base_price,
            features["occupancy_ratio"],
            features["days_until_travel"],
        )
        demand_multiplier, demand_adjustments, demand_reasons = self._calculate_demand_adjustment(
            base_price,
            float(demand_result.get("demand_ratio", 1.0) or 1.0),
            features["days_until_travel"],
        )
        event_pricing = self.calculate_dynamic_price_by_event(
            base_price=base_price,
            days_to_event=features["days_to_event"],
            event_markup=features["event_markup"],
            demand_multiplier=0.0,
            route_popularity_multiplier=0.0,
        )
        route_popularity_multiplier = features["route_popularity_multiplier"]
        group_booking_multiplier = features["group_booking_multiplier"]
        manual_peak_multiplier = self._get_manual_peak_rule_multiplier(
            travel_date,
            features["days_until_travel"],
        ) if not features["is_event_day"] else 0.0

        adjustments: List[Dict[str, Any]] = []
        surge_reasons: List[str] = []

        total_multiplier = event_pricing["total_multiplier"]
        adjustments.extend(self._build_event_adjustments(base_price, features, event_pricing))
        if features["event_name"]:
            surge_reasons.append(f"Special day pricing: {features['event_name']}")

        if occupancy_multiplier:
            total_multiplier += occupancy_multiplier
            adjustments.extend(occupancy_adjustments)
            surge_reasons.extend(occupancy_reasons)

        if demand_multiplier:
            total_multiplier += demand_multiplier
            adjustments.extend(demand_adjustments)
            surge_reasons.extend(demand_reasons)

        if route_popularity_multiplier:
            total_multiplier += route_popularity_multiplier
            adjustments.append(
                self._build_adjustment(
                    "Route Popularity",
                    base_price,
                    route_popularity_multiplier,
                )
            )
            surge_reasons.append("Popular route")

        if group_booking_multiplier:
            total_multiplier += group_booking_multiplier
            adjustments.append(
                self._build_adjustment(
                    f"Group Booking ({features['group_booking_size']} seats)",
                    base_price,
                    group_booking_multiplier,
                )
            )
            surge_reasons.append("Group booking")

        if manual_peak_multiplier:
            total_multiplier += manual_peak_multiplier
            adjustments.append(
                self._build_adjustment(
                    f"Peak Day Rule: {features['peak_day_name'] or 'Peak Day'}",
                    base_price,
                    manual_peak_multiplier,
                )
            )
            surge_reasons.append("Peak day rule")

        if features["is_weekend"]:
            # Increased base weekend surge to 15% as requested for "high price"
            weekend_base_surge = 0.15
            total_multiplier += weekend_base_surge
            adjustments.append(self._build_adjustment("Weekend Departure", base_price, weekend_base_surge))
            surge_reasons.append("Weekend")

            # Dynamic "Rush" implementation: additional surge if occupancy is significant
            if features["occupancy_ratio"] >= 0.45:
                # 10% extra for moderate rush, 20% extra for high rush
                rush_multiplier = 0.20 if features["occupancy_ratio"] >= 0.75 else 0.12
                total_multiplier += rush_multiplier
                rush_type = "Heavy Weekend Rush" if rush_multiplier >= 0.20 else "Weekend Booking Rush"
                adjustments.append(self._build_adjustment(rush_type, base_price, rush_multiplier))
                surge_reasons.append(rush_type)

        if features["is_peak_season"]:
            total_multiplier += 0.05
            adjustments.append(self._build_adjustment("Peak Season", base_price, 0.05))
            surge_reasons.append("Peak season")

        dynamic_price = round(base_price * max(total_multiplier, 0.75), 2)

        membership_discount_rate = min(float(features["membership_discount_rate"] or 0.0), 0.20)
        discounts: List[Dict[str, Any]] = []
        discount_amount = 0.0
        if membership_discount_rate > 0:
            discount_amount = round(dynamic_price * membership_discount_rate, 2)
            discounts.append(
                {
                    "type": "Membership Benefit",
                    "percentage": round(membership_discount_rate * 100, 2),
                    "amount": discount_amount,
                }
            )

        final_price = max(round(dynamic_price - discount_amount, 2), 100.0)
        total_discount = round(discount_amount + max(base_price - dynamic_price, 0.0), 2)
        trend = "up" if final_price > base_price else "down" if final_price < base_price else "stable"
        demand_level = ml_result.get("demand_level") or demand_result.get("demand_level") or "Medium"
        confidence = float(ml_result.get("confidence", demand_result.get("confidence", 0.35)) or 0.35)
        reason = self._build_reason(features, final_price, base_price)
        warning_message, countdown_label = self._build_event_messages(features)

        return {
            "schedule_id": str(schedule.id),
            "base_price": round(base_price, 2),
            "predicted_price": round(float(ml_result.get("predicted_price", base_price) or base_price), 2),
            "multiplier": round(final_price / base_price, 4) if base_price else 1.0,
            "final_price": round(final_price, 2),
            "reason": reason,
            "demand_level": demand_level,
            "occupancy_rate": round(float(schedule.occupancy_rate or 0.0), 2),
            "seats_remaining": schedule.available_seats,
            "confidence": round(confidence, 2),
            "price_breakdown": {
                "base_price": round(base_price, 2),
                "dynamic_price": round(dynamic_price, 2),
                "final_price": round(final_price, 2),
                "total_discount": total_discount,
                "adjustments": adjustments,
                "discounts": discounts,
            },
            "discount_applied": {
                "discounts": discounts,
                "total_discount": round(discount_amount, 2),
                "final_price": round(final_price, 2),
            },
            "surge_info": {
                "is_surge_active": final_price > base_price,
                "surge_multiplier": round(final_price / base_price, 4) if base_price else 1.0,
                "surge_reasons": list(dict.fromkeys(surge_reasons)),
            },
            "price_trend": {
                "trend": trend,
                "change_percentage": round(((final_price - base_price) / base_price) * 100, 2) if base_price else 0.0,
                "average_price": round((base_price + final_price) / 2, 2),
            },
            "demand_forecast": demand_result,
            "travel_event_type": features["event_type"] or "normal",
            "travel_event_name": features["event_name"],
            "days_until_travel": features["days_until_travel"],
            "days_to_event": features["days_to_event"],
            "event_date": features["event_date"],
            "event_phase": features["event_phase"],
            "warning_message": warning_message,
            "countdown_label": countdown_label,
        }

    def _safe_predict_price(self, features: Dict[str, Any], base_price: float) -> Dict[str, Any]:
        try:
            return ml_loader.predict_price(features)
        except Exception as exc:
            logger.warning("ML price prediction failed, using rules-based pricing: %s", exc)
            return {
                "predicted_price": round(base_price, 2),
                "confidence": 0.0,
                "demand_level": "Medium",
                "demand_forecast": None,
            }

    def _safe_predict_demand(
        self,
        ml_result: Dict[str, Any],
        route: Route,
        travel_date: date,
        occupancy_ratio: float,
    ) -> Dict[str, Any]:
        if ml_result.get("demand_forecast"):
            return ml_result["demand_forecast"]

        try:
            return ml_loader.predict_demand(
                route.source,
                route.destination,
                travel_date,
            )
        except Exception as exc:
            logger.warning("ML demand prediction failed, using occupancy fallback: %s", exc)
            demand_level = "High" if occupancy_ratio >= 0.75 else "Low" if occupancy_ratio <= 0.30 else "Medium"
            demand_ratio = 1.25 if occupancy_ratio >= 0.75 else 0.85 if occupancy_ratio <= 0.30 else 1.0
            return {
                "predicted_demand": round(occupancy_ratio * 100, 2),
                "demand_level": demand_level,
                "confidence": 0.0,
                "demand_ratio": demand_ratio,
                "model_used": "occupancy_fallback",
            }

    def _prepare_pricing_features(
        self,
        schedule: BusSchedule,
        bus: Bus,
        route: Route,
        user: Optional[User],
        pricing_context: Dict[str, Any],
    ) -> Dict[str, Any]:
        travel_date = schedule.departure_time.date()
        requested_seats = max(int(pricing_context.get("requested_seats") or 1), 1)
        group_booking_size = max(requested_seats, len(pricing_context.get("seat_numbers") or []))
        days_until_travel = max((travel_date - timezone.localdate()).days, 0)
        occupancy_ratio = float(schedule.occupancy_rate or 0.0) / 100.0

        event_context = calendar_service.get_event_window_context(
            travel_date,
            lookahead_days=self.EVENT_ADVANCE_LOOKAHEAD_DAYS,
            lookback_days=self.EVENT_POST_WINDOW_DAYS,
        )
        event_name, event_type, event_markup = self._resolve_context_event(event_context)
        peak_day = self._sync_calendar_peak_day(event_context)

        membership_discount_rate = 0.0
        if user and getattr(user, "membership_discount", None):
            membership_discount_rate = float(user.membership_discount or 0.0) / 100.0

        return {
            "travel_date": travel_date.isoformat(),
            "days_until_travel": days_until_travel,
            "days_to_event": event_context.get("days_until_event"),
            "event_date": event_context.get("event_date") or "",
            "event_phase": event_context.get("event_phase", "normal"),
            "event_name": event_name,
            "event_type": event_type,
            "event_markup": event_markup,
            "is_event_day": bool(event_name),
            "peak_day_name": peak_day.event_name if peak_day else "",
            "occupancy_ratio": occupancy_ratio,
            "route_popularity_multiplier": self._calculate_route_popularity_multiplier(route),
            "group_booking_multiplier": self._calculate_group_booking_multiplier(group_booking_size),
            "group_booking_size": group_booking_size,
            "is_weekend": int(travel_date.weekday() >= 5),
            "is_peak_season": int(is_peak_season(travel_date.month)),
            "membership_discount_rate": membership_discount_rate,
            "agency": bus.agency.name if bus.agency else "Unknown",
            "source": route.source,
            "destination": route.destination,
            "bus_type": bus.bus_type,
            "base_fare": float(schedule.base_price or 0.0),
            "duration": float(route.duration or 0.0),
            "total_seats": int(bus.total_seats or 0),
            "travel_month": travel_date.month,
            "travel_day_of_week": travel_date.weekday(),
            "calendar_source": event_context.get("source", "none"),
            "holiday_names": event_context.get("holiday_names", []),
            "requested_seats": requested_seats,
            "requested_seat_numbers": pricing_context.get("seat_numbers") or [],
        }

    def _resolve_context_event(self, context: Dict[str, Any]) -> Tuple[str, str, float]:
        if context.get("is_festival_day"):
            return (
                ((context.get("festival_names") or [None])[0]) or "",
                "festival",
                float(context.get("festival_multiplier", 0.0) or 0.0),
            )
        if context.get("is_special_day") or context.get("is_long_weekend"):
            names = (
                context.get("special_names")
                or context.get("long_weekend_names")
                or context.get("holiday_names")
                or [""]
            )
            return (
                names[0] or "",
                "holiday" if context.get("is_special_day") else "long_weekend",
                float(context.get("special_day_multiplier", 0.0) or 0.07),
            )
        return "", "", 0.0

    def _sync_calendar_peak_day(self, event_context: Dict[str, Any]) -> Optional[PeakDay]:
        event_date_raw = event_context.get("event_date")
        if not event_date_raw:
            return None

        try:
            event_date = date.fromisoformat(str(event_date_raw))
        except ValueError:
            return None

        event_name, event_type, event_markup = self._resolve_context_event(event_context)
        if not event_name:
            try:
                return PeakDay.objects.filter(date=event_date, is_active=True).first()
            except (OperationalError, DatabaseError) as exc:
                self._warn_schema_once("peak_days", exc)
                return None

        try:
            peak_day, _ = PeakDay.objects.update_or_create(
                date=event_date,
                defaults={
                    "event_name": event_name,
                    "type": "festival" if event_type == "festival" else "holiday",
                    "window_start": event_date - timedelta(days=self.EVENT_EARLY_WINDOW_DAYS),
                    "window_end": event_date + timedelta(days=self.EVENT_POST_WINDOW_DAYS),
                    "source": event_context.get("source", "calendar_api"),
                    "multiplier_override": Decimal(str(round(1.0 + event_markup, 2))),
                    "metadata": {
                        "holiday_names": event_context.get("holiday_names", []),
                        "festival_names": event_context.get("festival_names", []),
                        "special_names": event_context.get("special_names", []),
                        "long_weekend_names": event_context.get("long_weekend_names", []),
                    },
                    "is_active": True,
                },
            )
            return peak_day
        except (OperationalError, DatabaseError) as exc:
            self._warn_schema_once("peak_days", exc)
            return None

    def _calculate_occupancy_adjustment(
        self,
        base_price: float,
        occupancy_ratio: float,
        days_until_travel: int,
    ) -> Tuple[float, List[Dict[str, Any]], List[str]]:
        if occupancy_ratio >= 0.90:
            # Increased to 25% for near-full buses
            return 0.25, [self._build_adjustment("Peak Occupancy Surge", base_price, 0.25)], ["Near full capacity"]
        if occupancy_ratio >= 0.75:
            # Increased to 15% for high occupancy
            return 0.15, [self._build_adjustment("High Occupancy Surge", base_price, 0.15)], ["High occupancy"]
        if occupancy_ratio <= 0.35 and days_until_travel > 2:
            return -0.05, [self._build_adjustment("Low Occupancy Offer", base_price, -0.05)], []
        return 0.0, [], []

    def _calculate_demand_adjustment(
        self,
        base_price: float,
        demand_ratio: float,
        days_until_travel: int,
    ) -> Tuple[float, List[Dict[str, Any]], List[str]]:
        if demand_ratio >= 1.30:
            # Scaled up for "high price" - up to 22% additional markup
            markup = min((demand_ratio - 1.3) * 0.40 + 0.06, 0.22)
            return markup, [self._build_adjustment("Extreme Demand Surge", base_price, markup)], ["Unusually high demand"]
        if demand_ratio <= 0.85 and days_until_travel > 3:
            discount = min((0.85 - demand_ratio) * 0.20, 0.05)
            return -discount, [self._build_adjustment("Low Demand Offer", base_price, -discount)], []
        return 0.0, [], []

    def _calculate_route_popularity_multiplier(self, route: Route) -> float:
        total_routes = max(Route.objects.filter(is_active=True).count(), 1)
        route_booking_count = Booking.objects.filter(
            schedule__bus__route=route,
            booking_status__in=["confirmed", "pending", "completed"],
        ).count()
        average_bookings = Booking.objects.filter(
            booking_status__in=["confirmed", "pending", "completed"],
        ).count() / total_routes

        if average_bookings <= 0:
            return 0.0

        popularity_ratio = route_booking_count / average_bookings
        if popularity_ratio >= 1.75:
            return 0.08
        if popularity_ratio >= 1.30:
            return 0.05
        if popularity_ratio >= 1.05:
            return 0.02
        return 0.0

    def _calculate_group_booking_multiplier(self, requested_seats: int) -> float:
        if requested_seats < 3:
            return 0.0
        return min(0.02 * max(requested_seats - 2, 1), 0.10)

    def _get_manual_peak_rule_multiplier(self, travel_date: date, days_until_travel: int) -> float:
        try:
            peak_day = PeakDay.objects.filter(date=travel_date, is_active=True).first()
        except (OperationalError, DatabaseError) as exc:
            self._warn_schema_once("peak_days", exc)
            return 0.0
        if not peak_day:
            return 0.0

        if peak_day.multiplier_override:
            return max(float(peak_day.multiplier_override or 1.0) - 1.0, 0.0)

        rule = PricingRule.objects.filter(
            min_days__lte=days_until_travel,
            max_days__gte=days_until_travel,
            is_active=True,
        ).order_by("-priority", "id").first()
        if not rule:
            return 0.0
        return max(float(rule.multiplier or 1.0) - 1.0, 0.0)

    def _build_event_adjustments(
        self,
        base_price: float,
        features: Dict[str, Any],
        event_pricing: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        if not features["event_name"] or not event_pricing["event_delta"]:
            return []

        phase_label = {
            "pre_event": "Upcoming Holiday Pricing",
            "event_day": "Holiday Peak Pricing",
            "post_event": "Post-Holiday Pricing",
        }.get(event_pricing["phase"], "Event Pricing")

        return [
            self._build_adjustment(
                f"{phase_label}: {features['event_name']}",
                base_price,
                float(event_pricing["event_delta"] or 0.0),
            )
        ]

    def _build_adjustment(
        self,
        adjustment_type: str,
        base_price: float,
        multiplier_delta: float,
    ) -> Dict[str, Any]:
        return {
            "type": adjustment_type,
            "amount": round(base_price * multiplier_delta, 2),
            "multiplier": round(1.0 + multiplier_delta, 4),
        }

    def _build_reason(self, features: Dict[str, Any], final_price: float, base_price: float) -> str:
        event_name = features["event_name"]
        days_to_event = features["days_to_event"]
        if event_name:
            if days_to_event == 0:
                return f"Peak pricing active for {event_name}"
            if days_to_event is not None and days_to_event > 0:
                return f"Price adjusted for upcoming {event_name}"
            if days_to_event is not None and days_to_event < 0:
                return f"Price easing after {event_name}"
        if final_price > base_price:
            return "Dynamic demand-based pricing"
        if final_price < base_price:
            return "Discounted early booking price"
        return "Base price"

    def _build_event_messages(self, features: Dict[str, Any]) -> Tuple[str, str]:
        event_name = features["event_name"]
        days_to_event = features["days_to_event"]
        if not event_name or days_to_event is None:
            return "", ""

        if days_to_event > 0:
            day_text = "day" if days_to_event == 1 else "days"
            return (
                f"Prices may increase as {event_name} approaches.",
                f"{days_to_event} {day_text} until {event_name}",
            )
        if days_to_event == 0:
            return (
                f"Peak fares are active today due to {event_name}.",
                f"Today is {event_name}",
            )
        days_after = abs(days_to_event)
        day_text = "day" if days_after == 1 else "days"
        return (
            f"Holiday demand is cooling down after {event_name}.",
            f"{days_after} {day_text} after {event_name}",
        )

    def _upsert_snapshot(self, schedule: BusSchedule, pricing: Dict[str, Any]) -> None:
        event_date = pricing.get("event_date") or None
        peak_day = None
        if event_date:
            try:
                peak_day = PeakDay.objects.filter(
                    date=date.fromisoformat(str(event_date)),
                    is_active=True,
                ).first()
            except ValueError:
                peak_day = None

        adjustment_amount = round(
            float(pricing.get("final_price", 0.0) or 0.0) - float(pricing.get("base_price", 0.0) or 0.0),
            2,
        )
        adjustment_ratio = 0.0
        if float(pricing.get("base_price", 0.0) or 0.0) > 0:
            adjustment_ratio = adjustment_amount / float(pricing.get("base_price") or 1.0)

        seat_availability_ratio = 0.0
        if schedule.bus.total_seats:
            seat_availability_ratio = float(schedule.available_seats or 0) / float(schedule.bus.total_seats)

        try:
            DynamicPricingSnapshot.objects.update_or_create(
                schedule=schedule,
                snapshot_date=timezone.localdate(),
                defaults={
                    "route": schedule.bus.route,
                    "peak_day": peak_day,
                    "travel_date": schedule.departure_time.date(),
                    "event_date": event_date,
                    "event_name": pricing.get("travel_event_name", ""),
                    "event_type": pricing.get("travel_event_type", ""),
                    "event_phase": pricing.get("event_phase", "normal"),
                    "days_to_event": pricing.get("days_to_event"),
                    "base_price": Decimal(str(pricing.get("base_price", 0.0) or 0.0)),
                    "dynamic_price": Decimal(str(pricing.get("final_price", 0.0) or 0.0)),
                    "adjustment_amount": Decimal(str(adjustment_amount)),
                    "adjustment_ratio": Decimal(str(round(adjustment_ratio, 4))),
                    "demand_level": pricing.get("demand_level", ""),
                    "seat_availability_ratio": Decimal(str(round(seat_availability_ratio, 4))),
                    "route_popularity_multiplier": Decimal(
                        str(round(self._calculate_route_popularity_multiplier(schedule.bus.route), 4))
                    ),
                    "warning_message": pricing.get("warning_message", ""),
                    "countdown_label": pricing.get("countdown_label", ""),
                    "pricing_metadata": {
                        "reason": pricing.get("reason", ""),
                        "price_breakdown": pricing.get("price_breakdown", {}),
                        "surge_info": pricing.get("surge_info", {}),
                    },
                },
            )
        except (OperationalError, DatabaseError) as exc:
            self._warn_schema_once("dynamic_pricing_snapshots", exc)
            return

    def _warn_schema_once(self, key: str, exc: Exception) -> None:
        cache_key = f"{key}:{type(exc).__name__}:{exc}"
        if cache_key in self._schema_warning_cache:
            return
        self._schema_warning_cache.add(cache_key)
        logger.warning("Skipping optional pricing persistence for %s because the schema is outdated: %s", key, exc)

    def _fallback_response(self, schedule: BusSchedule, error_text: str) -> Dict[str, Any]:
        base_price = float(schedule.base_price or 0.0)
        return {
            "schedule_id": str(schedule.id),
            "base_price": round(base_price, 2),
            "predicted_price": round(base_price, 2),
            "multiplier": 1.0,
            "final_price": round(base_price, 2),
            "reason": f"Fallback pricing ({error_text})",
            "demand_level": "Medium",
            "occupancy_rate": round(float(schedule.occupancy_rate or 0.0), 2),
            "seats_remaining": schedule.available_seats,
            "confidence": 0.0,
            "price_breakdown": {
                "base_price": round(base_price, 2),
                "dynamic_price": round(base_price, 2),
                "final_price": round(base_price, 2),
                "total_discount": 0.0,
                "adjustments": [],
                "discounts": [],
            },
            "discount_applied": {
                "discounts": [],
                "total_discount": 0.0,
                "final_price": round(base_price, 2),
            },
            "surge_info": {
                "is_surge_active": False,
                "surge_multiplier": 1.0,
                "surge_reasons": [],
            },
            "price_trend": {
                "trend": "stable",
                "change_percentage": 0.0,
                "average_price": round(base_price, 2),
            },
            "demand_forecast": {},
            "travel_event_type": "normal",
            "travel_event_name": "",
            "days_until_travel": max((schedule.departure_time.date() - timezone.localdate()).days, 0),
            "days_to_event": None,
            "event_date": "",
            "event_phase": "normal",
            "warning_message": "",
            "countdown_label": "",
        }
