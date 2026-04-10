import csv
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import re

from django.conf import settings
from django.shortcuts import render, redirect
from decimal import Decimal
from django.db import transaction
from django.db.models import Q, Count, Avg, Sum
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.http import JsonResponse, HttpResponse
from django.template.loader import render_to_string
import io
from django.views.decorators.http import require_http_methods
from django.contrib.auth import login, logout
from django.urls import reverse

from rest_framework import status, viewsets, permissions, pagination
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from datetime import datetime, timedelta
import logging
import uuid
from urllib.parse import quote

# Serve frontend pages
def index_view(request):
    """Serve the main index page"""
    return render(request, 'index.html')

def _get_authenticated_home_url(request):
    redirect_target = str(request.GET.get("redirect", "")).strip()
    if redirect_target.startswith("/") and not redirect_target.startswith("//"):
        return redirect_target
    if _is_admin_user(request.user):
        return reverse("admin_portal")
    if _is_operator_user(request.user):
        return reverse("owner_dashboard")
    return reverse("dashboard_page")

def login_view(request):
    """Serve the login page"""
    if request.user.is_authenticated:
        logout(request)
    return render(request, 'login.html')

def register_view(request):
    """Serve the register page"""
    if request.user.is_authenticated:
        logout(request)
    return render(request, 'register.html')

def search_view(request):
    """Serve the search page"""
    return passenger_portal_view(request, "search-buses")

def dashboard_view(request):
    """Serve the dashboard page"""
    return passenger_portal_view(request, "dashboard")


def passenger_portal_view(request, page_slug="dashboard"):
    """Serve the passenger workspace with role-aware access control."""
    page_slug = (page_slug or "dashboard").strip().lower()
    if page_slug not in PASSENGER_PORTAL_PAGES:
        page_slug = "dashboard"

    page_meta = PASSENGER_PORTAL_PAGES[page_slug]
    requires_auth = page_meta.get("auth_required", False)

    if requires_auth and not request.user.is_authenticated:
        login_url = reverse("login_page")
        redirect_target = quote(request.get_full_path() or reverse("dashboard_page"))
        return redirect(f"{login_url}?redirect={redirect_target}")

    if requires_auth and _is_operator_user(request.user):
        return redirect("owner_dashboard")

    if requires_auth and _is_admin_user(request.user):
        return redirect("admin_pages", page_name="dashboard")

    return render(
        request,
        page_meta["template"],
        {
            "passenger_page_tab": page_slug,
            "passenger_page_meta": page_meta,
            "passenger_portal_pages": PASSENGER_PORTAL_PAGES,
            "passenger_page_name": page_meta["template"],
        },
    )


def passenger_bus_detail_view(request, schedule_id):
    """Serve the public bus details page before seat booking."""
    return render(
        request,
        "seat-selection.html",
        {
            "passenger_page_tab": "bus-details",
            "passenger_page_meta": {
                "title": "Bus Details",
                "subtitle": "View live seat availability, stops, timings, and onboard amenities.",
            },
            "passenger_page_name": "seat-selection.html",
            "passenger_schedule_id": str(schedule_id),
        },
    )

def owner_portal_view(request, page_slug="dashboard"):
    """Serve the bus operator workspace with role-aware access control."""
    page_slug = (page_slug or "dashboard").strip().lower()
    if page_slug not in OWNER_PORTAL_PAGES:
        page_slug = "dashboard"

    if not request.user.is_authenticated:
        login_url = reverse("login_page")
        redirect_target = quote(request.get_full_path() or reverse("owner_dashboard"))
        return redirect(f"{login_url}?redirect={redirect_target}")

    if not (_is_operator_user(request.user) or _is_admin_user(request.user)):
        return redirect("dashboard_page")

    return render(
        request,
        "bus-owner-dashboard.html",
        {
            "owner_page_tab": page_slug,
            "owner_page_meta": OWNER_PORTAL_PAGES[page_slug],
            "owner_portal_pages": OWNER_PORTAL_PAGES,
        },
    )


def admin_portal_view(request, page_slug="dashboard"):
    """Serve the admin workspace with role-aware access control."""
    page_slug = (page_slug or "dashboard").strip().lower()
    if page_slug not in ADMIN_PORTAL_PAGES:
        page_slug = "dashboard"

    if not request.user.is_authenticated:
        login_url = reverse("login_page")
        redirect_target = quote(request.get_full_path() or "/admin.html")
        return redirect(f"{login_url}?redirect={redirect_target}")

    if _is_operator_user(request.user):
        return redirect("owner_dashboard")
    if not _is_admin_user(request.user):
        return redirect("dashboard_page")

    return render(
        request,
        "admin.html",
        {
            "admin_page_tab": page_slug,
            "admin_page_meta": ADMIN_PORTAL_PAGES[page_slug],
            "admin_portal_pages": ADMIN_PORTAL_PAGES,
        },
    )

def admin_page_view(request, page_name):
    """Serve admin pages from frontend/admin/"""
    return render(request, f'admin/{page_name}.html')

from core.models import (
    User,
    BusAgency,
    Route,
    SavedRoute,
    FavoriteBus,
    Bus,
    Stop,
    Seat,
    BusSchedule,
    Booking,
    Cancellation,
    LoyaltyPoints,
    Membership,
    MembershipPayment,
    Payment,
    Notification,
    SystemAnalytics,
    PricingRule,
    PeakDay,
    FraudAlert,
    WomenSafetyAlert,
)
from api.serializers import (
    UserRegistrationSerializer,
    UserLoginSerializer,
    UserProfileSerializer,
    BusScheduleSerializer,
    BookingSerializer,
    CreateBookingSerializer,
    PaymentSerializer,
    NotificationSerializer,
    SavedRouteSerializer,
    FavoriteBusSerializer,
    CreateSavedRouteSerializer,
    CancellationSerializer,
    PricingRequestSerializer,
    PricingResponseSerializer,
    SearchRequestSerializer,
    FraudCheckRequestSerializer,
    FraudCheckResponseSerializer,
    SystemAnalyticsSerializer,
    PricingRuleSerializer,
    PeakDaySerializer,
    CreatePricingRuleSerializer,
    AdminStatsSerializer,
    DemandAnalyticsSerializer,
    RouteSerializer,
    BusSerializer,
    StopSerializer,
    StopManagementSerializer,
    StopStatusUpdateSerializer,
    SeatSerializer,
    SeatManagementSerializer,
    MembershipSerializer,
    MembershipPaymentSerializer,
    LoyaltyPointsSerializer,
    FraudAlertSerializer,
    AdminUserManagementSerializer,
    AdminUserUpdateSerializer,
)
from services.pricing_service import DynamicPricingService
from services.fraud_service import FraudDetectionService
from services.ml_service import ml_loader

logger = logging.getLogger(__name__)


PASSENGER_PORTAL_PAGES = {
    "dashboard": {
        "title": "Passenger Dashboard",
        "subtitle": "Manage trips, bookings, loyalty rewards, and real-time travel alerts.",
        "template": "dashboard.html",
        "auth_required": True,
    },
    "search-buses": {
        "title": "Search Buses",
        "subtitle": "Search routes, compare fares, and view live bus availability.",
        "template": "search.html",
        "auth_required": False,
    },
    "buses": {
        "title": "Bus Listing",
        "subtitle": "Browse available buses for the selected route and journey date.",
        "template": "search.html",
        "auth_required": False,
    },
    "seat-selection": {
        "title": "Seat Selection",
        "subtitle": "Review bus details, select seats, and continue to booking.",
        "template": "seat-selection.html",
        "auth_required": False,
    },
    "payment": {
        "title": "Payment",
        "subtitle": "Review the trip, confirm passenger details, and complete the booking.",
        "template": "payment.html",
        "auth_required": True,
    },
    "booking-confirmation": {
        "title": "Booking Confirmation",
        "subtitle": "Review ticket details, payment status, and your booking reference.",
        "template": "booking-success.html",
        "auth_required": True,
    },
    "upcoming-trips": {
        "title": "My Trips",
        "subtitle": "Track your upcoming journeys, trip status, and live route progress.",
        "template": "upcoming-trips.html",
        "auth_required": True,
    },
    "booking-history": {
        "title": "Booking History",
        "subtitle": "Review completed, cancelled, and past travel activity.",
        "template": "booking-history.html",
        "auth_required": True,
    },
    "cancel-booking": {
        "title": "Cancellation",
        "subtitle": "Cancel eligible tickets and review refund information before departure.",
        "template": "cancellation.html",
        "auth_required": True,
    },
    "saved-routes": {
        "title": "Saved Routes",
        "subtitle": "Quickly revisit your favorite and most-used routes.",
        "template": "saved-routes.html",
        "auth_required": True,
    },
    "favorite-buses": {
        "title": "Favorite Buses",
        "subtitle": "Review the buses you view most often and reopen their latest live schedules.",
        "template": "favorite-buses.html",
        "auth_required": True,
    },
    "loyalty": {
        "title": "Loyalty Points",
        "subtitle": "Track earned points, transactions, and available loyalty rewards.",
        "template": "loyalty.html",
        "auth_required": True,
    },
    "membership": {
        "title": "Premium Membership",
        "subtitle": "Manage membership plans, benefits, and premium fare perks.",
        "template": "membership.html",
        "auth_required": True,
    },
    "notifications": {
        "title": "Notifications",
        "subtitle": "View booking updates, fare changes, travel reminders, and alerts.",
        "template": "notifications.html",
        "auth_required": True,
    },
    "location-reminder": {
        "title": "Location Reminder",
        "subtitle": "See reminders for upcoming stops, route progress, and travel updates.",
        "template": "location-reminder.html",
        "auth_required": True,
    },
    "profile": {
        "title": "Profile",
        "subtitle": "Update your passenger profile and travel contact details.",
        "template": "profile.html",
        "auth_required": True,
    },
}


OWNER_PORTAL_PAGES = {
    "dashboard": {
        "title": "Bus Owner Dashboard",
        "subtitle": "Overview of buses, revenue, occupancy, and live demand alerts.",
    },
    "buses": {
        "title": "Bus Management",
        "subtitle": "Add buses, update fleet details, and configure seat inventory.",
    },
    "routes": {
        "title": "Route Management",
        "subtitle": "Create and manage route coverage, timings, and base fares.",
    },
    "add-stops": {
        "title": "Add Stops",
        "subtitle": "Add intermediate stops and expected reaching times for each route.",
    },
    "stop-status": {
        "title": "Stop Status Update",
        "subtitle": "Mark route progress live as the bus reaches each stop.",
    },
    "bookings": {
        "title": "Booking Management",
        "subtitle": "Track active passenger bookings, seat allocation, and travel status.",
    },
    "upcoming-trips": {
        "title": "Upcoming Trips",
        "subtitle": "Monitor scheduled departures, seat availability, and demand signals.",
    },
    "booking-history": {
        "title": "Booking History",
        "subtitle": "Review past bookings, cancellations, and trip-wise performance.",
    },
    "revenue": {
        "title": "Revenue Analytics",
        "subtitle": "Analyze daily, weekly, and monthly revenue performance by route.",
    },
    "demand-forecast": {
        "title": "Demand Forecast",
        "subtitle": "Use AI demand predictions to plan capacity and peak-day operations.",
    },
    "bus-features": {
        "title": "Bus Amenities",
        "subtitle": "Manage onboard services like Wi-Fi, charging ports, AC, and water.",
    },
    "safety": {
        "title": "Safety Management",
        "subtitle": "Configure women priority seats and safety-focused seating policies.",
    },
    "notifications": {
        "title": "Notifications & Alerts",
        "subtitle": "Stay updated on bookings, price changes, demand spikes, and reminders.",
    },
}


ADMIN_PORTAL_PAGES = {
    "dashboard": {
        "title": "Admin Dashboard",
        "subtitle": "Central platform monitoring for users, routes, bookings, pricing, and AI health.",
    },
    "users": {
        "title": "User Management",
        "subtitle": "Monitor passenger accounts, activity, verification, and suspension controls.",
    },
    "operators": {
        "title": "Bus Operator Management",
        "subtitle": "Review operator profiles, approvals, fleet counts, and compliance signals.",
    },
    "buses": {
        "title": "Bus Management",
        "subtitle": "View the entire fleet, seat inventory, route mapping, and amenities coverage.",
    },
    "routes": {
        "title": "Route Management",
        "subtitle": "Review route coverage, demand, fares, and operational configuration.",
    },
    "bookings": {
        "title": "Booking Monitoring",
        "subtitle": "Track live bookings, cancellations, payment state, and trip status across the platform.",
    },
    "revenue": {
        "title": "Revenue Analytics",
        "subtitle": "Analyze platform revenue by day, route, and AI pricing contribution.",
    },
    "demand-forecast": {
        "title": "Demand Forecast",
        "subtitle": "Inspect predicted demand, route trends, and seasonal traffic signals from the ML layer.",
    },
    "pricing": {
        "title": "Dynamic Pricing",
        "subtitle": "Compare base fare versus optimized fare and monitor active pricing adjustments.",
    },
    "fraud-detection": {
        "title": "Fraud Detection",
        "subtitle": "Review suspicious bookings, bot patterns, and risk alerts raised by the system.",
    },
    "notifications": {
        "title": "Notification Management",
        "subtitle": "Broadcast operational alerts and review recent system notifications delivered to users.",
    },
    "membership": {
        "title": "Loyalty & Membership",
        "subtitle": "Monitor plan distribution, loyalty balances, and premium user segments.",
    },
    "reports": {
        "title": "Report Generation",
        "subtitle": "Generate weekly, monthly, or yearly platform reports with live analytics, charts, and export-ready summaries.",
    },
    "peak-days": {
        "title": "Peak Days Management",
        "subtitle": "Configure peak travel dates and events that trigger dynamic pricing multipliers.",
    },
    "pricing-rules": {
        "title": "Pricing Rules Management",
        "subtitle": "Define rules for applying multipliers based on days remaining until peak travel events.",
    },
}


ADMIN_REPORT_PERIODS = {
    "weekly": {"label": "Weekly", "days": 7, "bucket": "day"},
    "monthly": {"label": "Monthly", "days": 30, "bucket": "day"},
    "yearly": {"label": "Yearly", "days": 365, "bucket": "month"},
}


def _month_start(dt_value):
    return dt_value.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def _next_month(dt_value):
    if dt_value.month == 12:
        return dt_value.replace(year=dt_value.year + 1, month=1, day=1)
    return dt_value.replace(month=dt_value.month + 1, day=1)


def _get_admin_report_window(period):
    period_key = str(period or "monthly").strip().lower()
    if period_key not in ADMIN_REPORT_PERIODS:
        period_key = "monthly"

    config = ADMIN_REPORT_PERIODS[period_key]
    end = timezone.localtime(timezone.now())

    if period_key == "yearly":
        start = _month_start(end) - timedelta(days=364)
        start = _month_start(start)
    else:
        start_date = end.date() - timedelta(days=config["days"] - 1)
        start = timezone.make_aware(
            datetime.combine(start_date, datetime.min.time()),
            timezone.get_current_timezone(),
        )

    return period_key, config, start, end


def _build_admin_report_buckets(period, start, end):
    buckets = []
    if period == "yearly":
        cursor = _month_start(start)
        end_cursor = _month_start(end)
        while cursor <= end_cursor:
            buckets.append(
                {
                    "key": cursor.strftime("%Y-%m"),
                    "label": cursor.strftime("%b %Y"),
                    "bookings": 0,
                    "confirmed": 0,
                    "cancelled": 0,
                    "revenue": 0.0,
                    "base_revenue": 0.0,
                    "notifications": 0,
                    "fraud_alerts": 0,
                }
            )
            cursor = _next_month(cursor)
        return buckets

    cursor_date = start.date()
    end_date = end.date()
    while cursor_date <= end_date:
        buckets.append(
            {
                "key": cursor_date.isoformat(),
                "label": cursor_date.strftime("%d %b"),
                "bookings": 0,
                "confirmed": 0,
                "cancelled": 0,
                "revenue": 0.0,
                "base_revenue": 0.0,
                "notifications": 0,
                "fraud_alerts": 0,
            }
        )
        cursor_date += timedelta(days=1)
    return buckets


def _get_admin_report_bucket_key(dt_value, period):
    localized = timezone.localtime(dt_value)
    if period == "yearly":
        return localized.strftime("%Y-%m")
    return localized.date().isoformat()


def _decimal_to_float(value):
    return float(value or 0)


def _format_currency_text(value):
    return f"Rs.{_decimal_to_float(value):,.0f}"


def _route_label_text(source, destination):
    source_label = str(source or "").strip()
    destination_label = str(destination or "").strip()
    if source_label and destination_label:
        return f"{source_label} -> {destination_label}"
    return source_label or destination_label or "Route unavailable"


def _safe_ratio(numerator, denominator):
    denominator_value = float(denominator or 0)
    if denominator_value <= 0:
        return 0.0
    return float(numerator or 0) / denominator_value


def _get_time_of_day_bucket(dt_value):
    local_dt = timezone.localtime(dt_value)
    hour = local_dt.hour
    if 5 <= hour < 10:
        return "morning", "Morning"
    if 10 <= hour < 14:
        return "midday", "Midday"
    if 14 <= hour < 18:
        return "afternoon", "Afternoon"
    if 18 <= hour < 22:
        return "evening", "Evening"
    return "night", "Night"


def _get_day_label(dt_value):
    return timezone.localtime(dt_value).strftime("%A")


def _compute_stop_delay_minutes(stop):
    expected_time = getattr(stop, "expected_reaching_time", None)
    actual_time = getattr(stop, "actual_reaching_time", None)
    if not expected_time or not actual_time:
        return None

    actual_local = timezone.localtime(actual_time)
    expected_local = timezone.make_aware(
        datetime.combine(actual_local.date(), expected_time),
        timezone.get_current_timezone(),
    )
    delay_minutes = (actual_local - expected_local).total_seconds() / 60.0
    return round(delay_minutes, 2)


def _build_admin_report_payload(period):
    period_key, config, start, end = _get_admin_report_window(period)

    bookings = list(
        Booking.objects.select_related(
            "schedule__bus__route",
            "schedule__bus__agency",
            "user",
        ).filter(booking_time__gte=start, booking_time__lte=end)
    )
    cancellations = list(
        Cancellation.objects.select_related(
            "booking__schedule__bus__route",
            "booking__schedule__bus__agency",
        ).filter(
            cancelled_at__gte=start,
            cancelled_at__lte=end,
        )
    )
    payments = list(
        Payment.objects.select_related("booking__schedule__bus__agency").filter(
            payment_time__gte=start,
            payment_time__lte=end,
        )
    )
    membership_payments = list(
        MembershipPayment.objects.select_related("user", "membership").filter(
            payment_time__gte=start,
            payment_time__lte=end,
            is_successful=True,
        )
    )
    loyalty_redemptions = list(
        LoyaltyPoints.objects.select_related("user").filter(
            created_at__gte=start,
            created_at__lte=end,
            transaction_type="redeemed",
        )
    )
    notifications = list(
        Notification.objects.select_related("user").filter(
            created_at__gte=start,
            created_at__lte=end,
        )
    )
    fraud_alerts = list(
        FraudAlert.objects.select_related("user", "booking").filter(
            created_at__gte=start,
            created_at__lte=end,
        )
    )
    schedules = list(
        BusSchedule.objects.select_related("bus__route", "bus__agency").filter(
            departure_time__gte=start,
            departure_time__lte=end,
        )
    )
    stop_updates = list(
        Stop.objects.select_related("bus__agency", "route__agency").filter(
            actual_reaching_time__gte=start,
            actual_reaching_time__lte=end,
            expected_reaching_time__isnull=False,
        )
    )
    safety_alerts = list(
        WomenSafetyAlert.objects.select_related("user").filter(
            created_at__gte=start,
            created_at__lte=end,
        )
    )

    buckets = _build_admin_report_buckets(period_key, start, end)
    bucket_lookup = {bucket["key"]: bucket for bucket in buckets}

    route_metrics = {}
    operator_metrics = {}
    booking_status_breakdown = defaultdict(int)
    notification_breakdown = defaultdict(int)
    fraud_severity_breakdown = defaultdict(int)
    fraud_type_breakdown = defaultdict(int)
    route_occupancy_map = defaultdict(list)
    payment_breakdown_map = defaultdict(lambda: {"label": "", "count": 0, "amount": 0.0})
    peak_day_map = defaultdict(lambda: {"day": "", "bookings": 0, "revenue": 0.0})
    time_slot_map = defaultdict(lambda: {"slot": "", "label": "", "avg_occupancy_samples": [], "schedule_count": 0})
    amenity_counts = defaultdict(int)
    agency_delay_map = defaultdict(lambda: {"agency": "", "delay_minutes": [], "stop_updates": 0})
    safety_type_breakdown = defaultdict(int)

    confirmed_bookings = []
    successful_trip_bookings = []
    total_revenue = 0.0
    total_base_revenue = 0.0

    for schedule in schedules:
        route_id = str(schedule.bus.route_id)
        route_occupancy_map[route_id].append(float(schedule.occupancy_rate or 0))
        slot_key, slot_label = _get_time_of_day_bucket(schedule.departure_time)
        slot_entry = time_slot_map[slot_key]
        slot_entry["slot"] = slot_key
        slot_entry["label"] = slot_label
        slot_entry["avg_occupancy_samples"].append(float(schedule.occupancy_rate or 0))
        slot_entry["schedule_count"] += 1

    for booking in bookings:
        bucket = bucket_lookup.get(_get_admin_report_bucket_key(booking.booking_time, period_key))
        booking_status = str(booking.booking_status or "pending").lower()
        booking_status_breakdown[booking_status] += 1
        if bucket:
            bucket["bookings"] += 1
            if booking_status == "confirmed":
                bucket["confirmed"] += 1
            elif booking_status == "cancelled":
                bucket["cancelled"] += 1

        route = getattr(getattr(getattr(booking, "schedule", None), "bus", None), "route", None)
        agency = getattr(getattr(booking.schedule, "bus", None), "agency", None) if booking.schedule_id else None
        route_id = str(route.id) if route else "unassigned-route"
        route_label = _route_label_text(route.source, route.destination) if route else "Route unavailable"
        metric = route_metrics.setdefault(
            route_id,
            {
                "route_id": route_id,
                "route": route_label,
                "confirmed_bookings": 0,
                "cancelled_bookings": 0,
                "bookings": 0,
                "revenue": 0.0,
                "base_revenue": 0.0,
                "avg_fare": 0.0,
                "occupancy_rate": 0.0,
                "_fare_samples": [],
            },
        )
        metric["bookings"] += 1

        if booking_status in {"confirmed", "completed"}:
            confirmed_bookings.append(booking)
            successful_trip_bookings.append(booking)
            final_price = _decimal_to_float(booking.final_price)
            base_price = _decimal_to_float(booking.base_fare)
            total_revenue += final_price
            total_base_revenue += base_price
            metric["confirmed_bookings"] += 1
            metric["revenue"] += final_price
            metric["base_revenue"] += base_price
            metric["_fare_samples"].append(final_price)
            if bucket:
                bucket["revenue"] += final_price
                bucket["base_revenue"] += base_price
            day_label = _get_day_label(booking.schedule.departure_time) if booking.schedule_id else "Unknown"
            day_metric = peak_day_map[day_label]
            day_metric["day"] = day_label
            day_metric["bookings"] += 1
            day_metric["revenue"] += final_price
            for amenity in list(getattr(getattr(booking.schedule, "bus", None), "amenities", []) or []):
                amenity_text = str(amenity or "").strip()
                if amenity_text:
                    amenity_counts[amenity_text] += 1
        elif booking_status == "cancelled":
            metric["cancelled_bookings"] += 1

        if agency:
            agency_id = str(agency.id)
            operator_metric = operator_metrics.setdefault(
                agency_id,
                {
                    "agency_id": agency_id,
                    "name": agency.name,
                    "revenue": 0.0,
                    "bookings": 0,
                },
            )
            operator_metric["bookings"] += 1
            if booking_status == "confirmed":
                operator_metric["revenue"] += _decimal_to_float(booking.final_price)

    for cancellation in cancellations:
        route = getattr(
            getattr(getattr(cancellation.booking, "schedule", None), "bus", None),
            "route",
            None,
        )
        route_id = str(route.id) if route else "unassigned-route"
        metric = route_metrics.setdefault(
            route_id,
            {
                "route_id": route_id,
                "route": _route_label_text(route.source, route.destination) if route else "Route unavailable",
                "confirmed_bookings": 0,
                "cancelled_bookings": 0,
                "bookings": 0,
                "revenue": 0.0,
                "base_revenue": 0.0,
                "avg_fare": 0.0,
                "occupancy_rate": 0.0,
                "_fare_samples": [],
            },
        )
        metric["cancelled_bookings"] += 1

    for notification in notifications:
        notification_type = str(notification.notification_type or "system_update").lower()
        notification_breakdown[notification_type] += 1
        bucket = bucket_lookup.get(_get_admin_report_bucket_key(notification.created_at, period_key))
        if bucket:
            bucket["notifications"] += 1

    for alert in fraud_alerts:
        severity = str(alert.severity or "medium").lower()
        fraud_severity_breakdown[severity] += 1
        fraud_type_breakdown[str(alert.alert_type or "suspicious_pattern").lower()] += 1
        bucket = bucket_lookup.get(_get_admin_report_bucket_key(alert.created_at, period_key))
        if bucket:
            bucket["fraud_alerts"] += 1

    for payment in payments:
        if not payment.is_successful:
            continue
        method_key = str(payment.payment_method or "unknown").lower()
        payment_entry = payment_breakdown_map[method_key]
        payment_entry["label"] = method_key.replace("_", " ").title()
        payment_entry["count"] += 1
        payment_entry["amount"] += _decimal_to_float(payment.amount)

    if loyalty_redemptions:
        loyalty_entry = payment_breakdown_map["loyalty_points"]
        loyalty_entry["label"] = "Loyalty Points"
        loyalty_entry["count"] += len(loyalty_redemptions)
        loyalty_entry["amount"] += float(sum(abs(item.points or 0) for item in loyalty_redemptions))

    for stop in stop_updates:
        delay_minutes = _compute_stop_delay_minutes(stop)
        if delay_minutes is None:
            continue
        agency = getattr(stop, "bus", None) and getattr(stop.bus, "agency", None)
        if agency is None:
            agency = getattr(stop, "route", None) and getattr(stop.route, "agency", None)
        agency_name = getattr(agency, "name", "Unassigned Agency")
        delay_entry = agency_delay_map[agency_name]
        delay_entry["agency"] = agency_name
        delay_entry["delay_minutes"].append(max(delay_minutes, 0.0))
        delay_entry["stop_updates"] += 1

    for alert in safety_alerts:
        safety_type_breakdown[str(alert.alert_type or "emergency").lower()] += 1

    route_rows = []
    for route_id, metric in route_metrics.items():
        fare_samples = metric.pop("_fare_samples", [])
        occupancy_samples = route_occupancy_map.get(route_id, [])
        metric["avg_fare"] = round(
            sum(fare_samples) / len(fare_samples),
            2,
        ) if fare_samples else 0.0
        metric["occupancy_rate"] = round(
            sum(occupancy_samples) / len(occupancy_samples),
            2,
        ) if occupancy_samples else 0.0
        metric["ai_delta"] = round(metric["revenue"] - metric["base_revenue"], 2)
        route_rows.append(metric)

    route_rows.sort(
        key=lambda item: (
            item["revenue"],
            item["confirmed_bookings"],
            item["bookings"],
        ),
        reverse=True,
        )

    top_routes = route_rows[:8]
    top_route = top_routes[0] if top_routes else None
    top_routes_by_volume = sorted(
        route_rows,
        key=lambda item: (item["confirmed_bookings"], item["bookings"], item["revenue"]),
        reverse=True,
    )[:5]
    top_routes_by_revenue = route_rows[:5]
    underperforming_routes = sorted(
        route_rows,
        key=lambda item: (item["occupancy_rate"], item["confirmed_bookings"], item["revenue"]),
    )[:5]
    top_operator = max(
        operator_metrics.values(),
        key=lambda item: (item["revenue"], item["bookings"]),
        default=None,
    )

    successful_payments = [payment for payment in payments if payment.is_successful]
    failed_payments = [payment for payment in payments if not payment.is_successful]
    total_payment_volume = sum(_decimal_to_float(payment.amount) for payment in successful_payments)
    total_refunded_amount = round(
        sum(_decimal_to_float(item.refund_amount) for item in cancellations),
        2,
    )

    passengers = User.objects.filter(role="user")
    membership_distribution = {
        "regular": passengers.filter(membership_type="regular").count(),
        "silver": passengers.filter(membership_type="silver").count(),
        "gold": passengers.filter(membership_type="gold").count(),
        "platinum": passengers.filter(membership_type="platinum").count(),
    }

    active_routes_count = Route.objects.filter(is_active=True).count()
    active_buses_count = Bus.objects.filter(is_active=True).count()
    avg_occupancy = round(
        sum(float(schedule.occupancy_rate or 0) for schedule in schedules) / len(schedules),
        2,
    ) if schedules else 0.0

    avg_ticket_price = round(total_revenue / len(confirmed_bookings), 2) if confirmed_bookings else 0.0
    pricing_delta = round(total_revenue - total_base_revenue, 2)
    pricing_delta_pct = round(
        ((pricing_delta / total_base_revenue) * 100) if total_base_revenue else 0.0,
        2,
    )
    total_booked_seats = sum(
        len(_normalize_seat_numbers(getattr(booking, "seat_numbers", [])))
        for booking in successful_trip_bookings
    )
    completed_trips_count = BusSchedule.objects.filter(
        arrival_time__gte=start,
        arrival_time__lte=min(end, timezone.now()),
    ).count()
    new_passenger_registrations = User.objects.filter(
        role="user",
        created_at__gte=start,
        created_at__lte=end,
    ).count()
    new_operator_signups = User.objects.filter(
        role="bus_owner",
        created_at__gte=start,
        created_at__lte=end,
    ).count()
    conversion_rate = round(
        _safe_ratio(len(successful_trip_bookings), len(bookings)) * 100,
        2,
    )
    cancellation_rate = round(
        _safe_ratio(len(cancellations), len(bookings)) * 100,
        2,
    )
    surge_tickets = sum(
        1
        for booking in successful_trip_bookings
        if _decimal_to_float(booking.final_price) > _decimal_to_float(booking.base_fare)
    )
    base_tickets = max(len(successful_trip_bookings) - surge_tickets, 0)
    payment_events_total = sum(item["count"] for item in payment_breakdown_map.values()) or 0
    payment_breakdown = sorted(
        [
            {
                "method": key,
                "label": value["label"] or key.replace("_", " ").title(),
                "count": value["count"],
                "amount": round(value["amount"], 2),
                "share": round(_safe_ratio(value["count"], payment_events_total) * 100, 2),
            }
            for key, value in payment_breakdown_map.items()
        ],
        key=lambda item: (item["count"], item["amount"]),
        reverse=True,
    )
    agency_earnings = sorted(
        [
            {
                **item,
                "avg_booking_value": round(_safe_ratio(item["revenue"], item["bookings"]), 2),
            }
            for item in operator_metrics.values()
        ],
        key=lambda item: (item["revenue"], item["bookings"]),
        reverse=True,
    )[:8]
    occupancy_heatmap = [
        {
            "slot": item["slot"],
            "label": item["label"],
            "avg_occupancy": round(
                sum(item["avg_occupancy_samples"]) / len(item["avg_occupancy_samples"]),
                2,
            ) if item["avg_occupancy_samples"] else 0.0,
            "schedule_count": item["schedule_count"],
        }
        for item in sorted(
            time_slot_map.values(),
            key=lambda value: ["morning", "midday", "afternoon", "evening", "night"].index(value["slot"]),
        )
    ]
    peak_travel_days = sorted(
        peak_day_map.values(),
        key=lambda item: (item["bookings"], item["revenue"]),
        reverse=True,
    )
    amenities_popularity = sorted(
        [
            {
                "amenity": amenity,
                "count": count,
                "share": round(_safe_ratio(count, sum(amenity_counts.values())) * 100, 2),
            }
            for amenity, count in amenity_counts.items()
        ],
        key=lambda item: item["count"],
        reverse=True,
    )[:8]
    punctuality_by_agency = sorted(
        [
            {
                "agency": agency_name,
                "avg_delay_minutes": round(sum(item["delay_minutes"]) / len(item["delay_minutes"]), 2) if item["delay_minutes"] else 0.0,
                "stop_updates": item["stop_updates"],
            }
            for agency_name, item in agency_delay_map.items()
        ],
        key=lambda item: item["avg_delay_minutes"],
        reverse=True,
    )
    avg_delay_minutes = round(
        _safe_ratio(
            sum(sum(item["delay_minutes"]) for item in agency_delay_map.values()),
            sum(len(item["delay_minutes"]) for item in agency_delay_map.values()),
        ),
        2,
    )
    safety_resolution_minutes = [
        (timezone.localtime(alert.resolved_at) - timezone.localtime(alert.created_at)).total_seconds() / 60.0
        for alert in safety_alerts
        if alert.resolved_at
    ]
    avg_safety_resolution_minutes = round(
        _safe_ratio(sum(safety_resolution_minutes), len(safety_resolution_minutes)),
        2,
    )
    membership_growth = {
        "upgrades": len(membership_payments),
        "plan_breakdown": {
            "silver": sum(1 for item in membership_payments if item.plan_type == "silver"),
            "gold": sum(1 for item in membership_payments if item.plan_type == "gold"),
            "platinum": sum(1 for item in membership_payments if item.plan_type == "platinum"),
        },
        "revenue": round(sum(_decimal_to_float(item.amount) for item in membership_payments), 2),
    }

    try:
        ml_loader.load_models()
        ml_accuracy = max(
            0.0,
            float((ml_loader.price_metadata.get("performance_metrics", {}) or {}).get("r2") or 0.0) * 100.0,
        )
    except Exception:
        ml_accuracy = 0.0

    demand_accuracy_rows = []
    compared_routes = set()
    for schedule in schedules[:24]:
        try:
            forecast = ml_loader.predict_demand(
                schedule.bus.route.source,
                schedule.bus.route.destination,
                schedule.departure_time.date(),
            )
        except Exception:
            continue
        predicted_demand = float(forecast.get("predicted_demand", 0.0) or 0.0)
        actual_booked = max(int(schedule.bus.total_seats or 0) - int(schedule.available_seats or 0), 0)
        predicted_occupancy_pct = min(
            _safe_ratio(predicted_demand, max(int(schedule.bus.total_seats or 0), 1)) * 100,
            100.0,
        )
        actual_occupancy_pct = float(schedule.occupancy_rate or 0.0)
        accuracy_pct = max(0.0, 100.0 - abs(predicted_occupancy_pct - actual_occupancy_pct))
        route_name = _route_label_text(schedule.bus.route.source, schedule.bus.route.destination)
        compared_routes.add(route_name)
        demand_accuracy_rows.append(
            {
                "schedule_id": str(schedule.id),
                "route": route_name,
                "travel_date": schedule.departure_time.date().isoformat(),
                "predicted_demand": round(predicted_demand, 2),
                "actual_booked": actual_booked,
                "predicted_occupancy": round(predicted_occupancy_pct, 2),
                "actual_occupancy": round(actual_occupancy_pct, 2),
                "accuracy": round(accuracy_pct, 2),
            }
        )

    demand_accuracy = {
        "average_accuracy": round(
            _safe_ratio(sum(item["accuracy"] for item in demand_accuracy_rows), len(demand_accuracy_rows)),
            2,
        ),
        "compared_schedules": len(demand_accuracy_rows),
        "compared_routes": len(compared_routes),
        "rows": sorted(demand_accuracy_rows, key=lambda item: item["accuracy"], reverse=True)[:8],
    }
    fraud_bot_like_attempts = sum(
        1
        for alert in fraud_alerts
        if str(alert.alert_type or "").lower() in {"multiple_accounts", "ip_mismatch", "suspicious_pattern"}
    )

    most_common_notification = max(
        notification_breakdown.items(),
        key=lambda item: item[1],
        default=("system_update", 0),
    )
    highlights = []
    if top_route:
        highlights.append(
            {
                "title": "Top performing route",
                "message": f"{top_route['route']} generated {_format_currency_text(top_route['revenue'])} from {top_route['confirmed_bookings']} confirmed bookings.",
                "badge": "Revenue leader",
                "badge_class": "success",
            }
        )
    highlights.append(
        {
            "title": "Dynamic pricing uplift",
            "message": f"AI-adjusted fares changed revenue by {_format_currency_text(pricing_delta)} ({pricing_delta_pct:.1f}%) over stored base fares in this {config['label'].lower()} window.",
            "badge": "Pricing",
            "badge_class": "info",
        }
    )
    if fraud_alerts:
        highlights.append(
            {
                "title": "Fraud monitoring",
                "message": f"{len(fraud_alerts)} fraud alerts were generated, with {sum(1 for alert in fraud_alerts if alert.is_resolved)} resolved during this period.",
                "badge": "Risk",
                "badge_class": "warning",
            }
        )
    highlights.append(
        {
            "title": "User communication",
            "message": f"{len(notifications)} notifications were sent. Most common type: {most_common_notification[0].replace('_', ' ').title()} ({most_common_notification[1]}).",
            "badge": "Engagement",
            "badge_class": "info",
        }
    )
    if top_operator:
        highlights.append(
            {
                "title": "Best earning operator",
                "message": f"{top_operator['name']} processed {top_operator['bookings']} bookings and generated {_format_currency_text(top_operator['revenue'])}.",
                "badge": "Operator",
                "badge_class": "success",
            }
        )
    if underperforming_routes:
        highlights.append(
            {
                "title": "Underperforming route watchlist",
                "message": f"{underperforming_routes[0]['route']} currently has {underperforming_routes[0]['occupancy_rate']:.1f}% occupancy and may need pricing or marketing action.",
                "badge": "Route",
                "badge_class": "warning",
            }
        )

    return {
        "period": period_key,
        "period_label": config["label"],
        "generated_at": timezone.localtime(timezone.now()).isoformat(),
        "range": {
            "start": start.isoformat(),
            "end": end.isoformat(),
            "label": f"{start.strftime('%d %b %Y')} - {end.strftime('%d %b %Y')}",
        },
        "summary": {
            "platform_users": User.objects.filter(role="user").count(),
            "bus_operators": User.objects.filter(role="bus_owner").count(),
            "active_buses": active_buses_count,
            "active_routes": active_routes_count,
            "confirmed_bookings": len(confirmed_bookings),
            "cancelled_bookings": len(cancellations),
            "total_bookings": len(bookings),
            "total_booked_seats": total_booked_seats,
            "completed_trips": completed_trips_count,
            "revenue_total": round(total_revenue, 2),
            "base_revenue_total": round(total_base_revenue, 2),
            "pricing_delta": pricing_delta,
            "pricing_delta_pct": pricing_delta_pct,
            "avg_ticket_price": avg_ticket_price,
            "avg_occupancy": avg_occupancy,
            "conversion_rate": conversion_rate,
            "cancellation_rate": cancellation_rate,
            "successful_payments": len(successful_payments),
            "failed_payments": len(failed_payments),
            "payment_volume": round(total_payment_volume, 2),
            "refund_total": total_refunded_amount,
            "notifications_sent": len(notifications),
            "fraud_alerts": len(fraud_alerts),
            "premium_memberships": sum(
                membership_distribution.get(plan, 0)
                for plan in ("silver", "gold", "platinum")
            ),
            "ml_accuracy": round(ml_accuracy, 2),
        },
        "executive_summary": {
            "platform_health": {
                "revenue_total": round(total_revenue, 2),
                "booked_seats": total_booked_seats,
                "completed_trips": completed_trips_count,
            },
            "user_growth": {
                "new_passengers": new_passenger_registrations,
                "new_operators": new_operator_signups,
            },
            "success_ratio": {
                "successful_bookings": len(successful_trip_bookings),
                "cancellations": len(cancellations),
                "conversion_rate": conversion_rate,
            },
            "ai_impact": {
                "uplift_value": pricing_delta,
                "uplift_percent": pricing_delta_pct,
            },
        },
        "booking_status_breakdown": {
            "pending": booking_status_breakdown["pending"],
            "confirmed": booking_status_breakdown["confirmed"],
            "cancelled": booking_status_breakdown["cancelled"],
            "completed": booking_status_breakdown["completed"],
        },
        "membership_distribution": membership_distribution,
        "notification_breakdown": dict(notification_breakdown),
        "fraud_breakdown": {
            "severity": dict(fraud_severity_breakdown),
            "type": dict(fraud_type_breakdown),
            "resolved": sum(1 for alert in fraud_alerts if alert.is_resolved),
            "open": sum(1 for alert in fraud_alerts if not alert.is_resolved),
            "bot_like_attempts": fraud_bot_like_attempts,
        },
        "highlights": highlights,
        "series": buckets,
        "top_routes": top_routes,
        "route_details": route_rows,
        "operators": agency_earnings,
        "pricing": {
            "optimized_revenue": round(total_revenue, 2),
            "base_revenue": round(total_base_revenue, 2),
            "uplift_value": pricing_delta,
            "uplift_percent": pricing_delta_pct,
        },
        "financials": {
            "payment_breakdown": payment_breakdown,
            "agency_earnings": agency_earnings,
            "refund_total": total_refunded_amount,
            "successful_payments": len(successful_payments),
            "failed_payments": len(failed_payments),
        },
        "route_inventory": {
            "top_routes_by_volume": top_routes_by_volume,
            "top_routes_by_revenue": top_routes_by_revenue,
            "underperforming_routes": underperforming_routes,
            "occupancy_heatmap": occupancy_heatmap,
            "peak_travel_days": peak_travel_days,
        },
        "ai_insights": {
            "demand_forecast_accuracy": demand_accuracy,
            "pricing_adjustments": {
                "surge_tickets": surge_tickets,
                "base_tickets": base_tickets,
                "surge_percentage": round(_safe_ratio(surge_tickets, len(successful_trip_bookings)) * 100, 2),
                "base_percentage": round(_safe_ratio(base_tickets, len(successful_trip_bookings)) * 100, 2),
            },
            "fraud_detection_log": {
                "total_alerts": len(fraud_alerts),
                "bot_like_attempts": fraud_bot_like_attempts,
                "critical_alerts": fraud_severity_breakdown["critical"],
                "high_alerts": fraud_severity_breakdown["high"],
                "resolved_alerts": sum(1 for alert in fraud_alerts if alert.is_resolved),
            },
            "safety_metrics": {
                "total_alerts": len(safety_alerts),
                "resolved_alerts": sum(1 for alert in safety_alerts if alert.resolved_at),
                "avg_resolution_minutes": avg_safety_resolution_minutes,
                "frequency_by_type": dict(safety_type_breakdown),
            },
        },
        "operational_metrics": {
            "punctuality": {
                "average_delay_minutes": avg_delay_minutes,
                "agency_breakdown": punctuality_by_agency[:8],
            },
            "amenities_popularity": {
                "data_source": "confirmed_bookings",
                "items": amenities_popularity,
            },
            "membership_growth": membership_growth,
        },
    }


def _normalize_seat_numbers(seat_numbers):
    return [str(seat).strip() for seat in seat_numbers if str(seat).strip()]


def _seat_sort_key(seat_number):
    seat_text = str(seat_number)
    return (0, int(seat_text)) if seat_text.isdigit() else (1, seat_text)


def _coerce_positive_int(value, default=1):
    try:
        return max(int(value), 1)
    except (TypeError, ValueError):
        return default


def _seat_alpha_to_number(label):
    label = str(label or "").strip().upper()
    value = 0
    for char in label:
        if "A" <= char <= "Z":
            value = (value * 26) + (ord(char) - ord("A") + 1)
    return value


def _get_seat_position(seat):
    raw_row = getattr(seat, "row_number", None)
    raw_col = getattr(seat, "column_number", None)
    row_number = int(raw_row) if raw_row is not None else -1
    column_number = int(raw_col) if raw_col is not None else -1
    deck = str(getattr(seat, "deck", "") or "single")

    if row_number >= 0 and column_number >= 0:
        return deck, row_number, column_number

    seat_text = str(
        getattr(seat, "seat_number", "") or getattr(seat, "seat_label", "")
    ).strip()
    trailing_alpha_match = re.match(r"^(\d+)\s*([A-Za-z]+)$", seat_text)
    leading_alpha_match = re.match(r"^([A-Za-z]+)\s*(\d+)$", seat_text)

    if row_number <= 0:
        if trailing_alpha_match:
            row_number = int(trailing_alpha_match.group(1))
        elif leading_alpha_match:
            row_number = int(leading_alpha_match.group(2))

    if column_number <= 0:
        if trailing_alpha_match:
            column_number = _seat_alpha_to_number(trailing_alpha_match.group(2))
        elif leading_alpha_match:
            column_number = _seat_alpha_to_number(leading_alpha_match.group(1))

    if row_number > 0 and column_number > 0:
        return deck, row_number, column_number
    return None


def _extract_women_safety_assignment(booking):
    pricing_context = getattr(booking, "pricing_context", {}) or {}
    assignment = pricing_context.get("women_safety_assignment") or {}
    return assignment if isinstance(assignment, dict) else {}


def _get_booking_effective_gender(booking):
    assignment = _extract_women_safety_assignment(booking)
    profile_gender = str(
        getattr(getattr(booking, "user", None), "gender", "") or ""
    ).strip().lower()
    assignment_gender = str(assignment.get("gender") or "").strip().lower()
    pricing_gender = str(
        (getattr(booking, "pricing_context", {}) or {}).get("gender") or ""
    ).strip().lower()

    for gender in (profile_gender, assignment_gender, pricing_gender):
        if gender in {"male", "female", "other"}:
            return gender

    assignment_reason = str(assignment.get("reason") or "").strip().lower()
    protected_adjacent = assignment.get("protected_adjacent_seats") or []
    if protected_adjacent or "women-priority" in assignment_reason or "female" in assignment_reason:
        return "female"
    return ""


def _get_dynamic_women_only_seat_map(
    schedule,
    active_bookings=None,
    occupied_seats=None,
    exclude_booking_ids=None,
):
    if not schedule:
        return {}

    excluded = {str(booking_id) for booking_id in (exclude_booking_ids or [])}
    bookings = active_bookings
    if bookings is None:
        bookings = Booking.objects.filter(
            schedule=schedule,
            booking_status__in=["confirmed", "pending"],
        )

    occupied_set = {str(seat) for seat in (occupied_seats or [])}
    protected_map = {}

    # Collect all female bookings for live adjacency computation.
    # We always compute live (instead of reading stored protected_adjacent_seats)
    # because stored data from older bookings may have used a broader protection
    # rule (all 4 neighbours) that has since been narrowed to col+1 only.
    female_bookings = []

    for booking in bookings:
        if str(getattr(booking, "id", "")) in excluded:
            continue

        booking_gender = _get_booking_effective_gender(booking)

        source_seats = _normalize_seat_numbers(getattr(booking, "seat_numbers", []))

        if booking_gender == "female" and source_seats:
            female_bookings.append((booking, source_seats))

    # Live-compute col+1 adjacent protection for every female booking
    existing_protected = set()
    for booking, source_seats in female_bookings:
        live_adjacent = _get_adjacent_women_only_seats(
            schedule,
            source_seats,
            occupied_seats=occupied_set,
            existing_protected_seat_map={k: {} for k in existing_protected},
        )
        for seat_number in live_adjacent:
            if seat_number in occupied_set:
                continue
            if seat_number not in protected_map:
                protected_map[seat_number] = {
                    "booking_id": str(booking.id),
                    "source_seats": source_seats,
                    "reason": "Nearby seat reserved as women-only for safety",
                }
        existing_protected.update(live_adjacent)

    return protected_map


def _get_woman_occupied_seat_map(
    schedule,
    active_bookings=None,
    exclude_booking_ids=None,
):
    if not schedule:
        return {}

    excluded = {str(booking_id) for booking_id in (exclude_booking_ids or [])}
    bookings = active_bookings
    if bookings is None:
        bookings = Booking.objects.filter(
            schedule=schedule,
            booking_status__in=["confirmed", "pending", "completed"],
        ).select_related("user")

    occupied_map = {}
    for booking in bookings:
        if str(getattr(booking, "id", "")) in excluded:
            continue

        assignment = _extract_women_safety_assignment(booking)
        booking_gender = _get_booking_effective_gender(booking)
        if booking_gender != "female":
            continue

        for seat_number in _normalize_seat_numbers(getattr(booking, "seat_numbers", [])):
            occupied_map[seat_number] = {
                "booking_id": str(booking.id),
                "reason": (
                    assignment.get("reason")
                    or "Seat booked by a female passenger"
                ),
            }

    return occupied_map


def _get_adjacent_women_only_seats(
    schedule,
    assigned_seat_numbers,
    occupied_seats=None,
    existing_protected_seat_map=None,
):
    configured_seats = list(
        Seat.objects.filter(
            bus=schedule.bus,
            is_active=True,
        ).order_by("row_number", "column_number", "seat_number")
    )
    if not configured_seats:
        return []

    occupied_set = {str(seat) for seat in (occupied_seats or [])}
    assigned_set = {str(seat) for seat in assigned_seat_numbers}
    existing_protected = set((existing_protected_seat_map or {}).keys())

    seat_lookup = {}
    position_index = {}
    for seat in configured_seats:
        seat_number = str(seat.seat_number)
        seat_lookup[seat_number] = seat
        position = _get_seat_position(seat)
        if not position:
            continue
        position_index[seat_number] = position

    protected_seats = set()
    for assigned_seat in assigned_set:
        seat = seat_lookup.get(str(assigned_seat))
        if not seat:
            continue
        position = position_index.get(str(assigned_seat))
        if not position:
            continue
        deck, row_number, column_number = position

        for candidate_seat in configured_seats:
            candidate_number = str(candidate_seat.seat_number)
            if candidate_number in assigned_set:
                continue
            if candidate_number in occupied_set:
                continue
            if candidate_number in existing_protected:
                continue

            candidate_position = position_index.get(candidate_number)
            if not candidate_position:
                continue
            candidate_deck, candidate_row, candidate_column = candidate_position

            # Only protect the immediately next seat (col + 1) in the same row and deck
            if (
                candidate_deck == deck
                and candidate_row == row_number
                and candidate_column == column_number + 1
            ):
                protected_seats.add(candidate_number)

    return sorted(list(protected_seats), key=_seat_sort_key)


def _get_women_only_restricted_seats(user, seat_numbers, protected_seat_map, schedule=None):
    if str(getattr(user, "gender", "")).lower() == "female":
        return []
    protected_numbers = set((protected_seat_map or {}).keys())
    requested_numbers = {str(seat) for seat in seat_numbers}
    return sorted(protected_numbers.intersection(requested_numbers), key=_seat_sort_key)


def _get_profile_booking_gender(user, requested_gender=None):
    profile_gender = str(getattr(user, "gender", "") or "").strip().lower()
    submitted_gender = str(requested_gender or "").strip().lower()

    if profile_gender in {"male", "female", "other"}:
        return profile_gender
    if submitted_gender in {"male", "female", "other"}:
        return submitted_gender
    return "male"


def _are_same_side_neighbors(source_seat, candidate_seat):
    source_position = _get_seat_position(source_seat)
    candidate_position = _get_seat_position(candidate_seat)
    if not source_position or not candidate_position:
        return False

    source_deck, source_row, source_column = source_position
    candidate_deck, candidate_row, candidate_column = candidate_position
    if source_deck != candidate_deck or source_row != candidate_row:
        return False
    if abs(candidate_column - source_column) != 1:
        return False

    # In the standard 2+2 layout the aisle sits between the two aisle seats.
    # Avoid crossing that aisle boundary (for example column 2 <-> 3).
    if bool(getattr(source_seat, "is_aisle", False)) and bool(
        getattr(candidate_seat, "is_aisle", False)
    ):
        return False
    return True


def _is_admin_user(user):
    return bool(
        user
        and user.is_authenticated
        and (user.is_superuser or getattr(user, "role", "") == "admin")
    )


def _is_operator_user(user):
    return bool(
        user
        and user.is_authenticated
        and getattr(user, "role", "") == "bus_owner"
    )


def _get_agency_for_user(user):
    if not getattr(user, "is_authenticated", False):
        return None
    return BusAgency.objects.filter(owner=user).first()


def _get_pricing_user(request):
    user = getattr(request, "user", None)
    return user if getattr(user, "is_authenticated", False) else None


def _save_route_for_user(
    user,
    source,
    destination,
    route=None,
    created_from_booking=False,
):
    if not getattr(user, "is_authenticated", False):
        return None

    normalized_source = str(source or "").strip().title()
    normalized_destination = str(destination or "").strip().title()
    if not normalized_source or not normalized_destination:
        return None

    saved_route, created = SavedRoute.objects.get_or_create(
        user=user,
        source=normalized_source,
        destination=normalized_destination,
        defaults={
            "route": route,
            "created_from_booking": created_from_booking,
        },
    )

    update_fields = ["last_used_at"]
    saved_route.last_used_at = timezone.now()
    if route and not saved_route.route_id:
        saved_route.route = route
        update_fields.append("route")
    if created_from_booking and not saved_route.created_from_booking:
        saved_route.created_from_booking = True
        update_fields.append("created_from_booking")
    saved_route.save(update_fields=update_fields)
    return saved_route


def _build_saved_route_payload(saved_route):
    bookings = (
        Booking.objects.filter(
            user=saved_route.user,
            booking_status__in=["confirmed", "completed", "cancelled"],
            schedule__bus__route__source__iexact=saved_route.source,
            schedule__bus__route__destination__iexact=saved_route.destination,
        )
        .select_related("schedule")
        .order_by("-schedule__departure_time")
    )
    booking_count = bookings.count()
    last_trip = bookings.first()

    payload = SavedRouteSerializer(saved_route).data
    payload["booking_count"] = booking_count
    payload["last_travel_date"] = (
        last_trip.schedule.departure_time.isoformat()
        if last_trip and last_trip.schedule_id
        else None
    )
    payload["latest_booking_id"] = str(last_trip.id) if last_trip else None
    return payload


def _dedupe_schedule_results(schedules):
    seen = set()
    unique_schedules = []

    for schedule in schedules:
        identity = (
            str(getattr(schedule, "bus_id", "")),
            getattr(schedule, "departure_time", None),
            getattr(schedule, "arrival_time", None),
        )
        if identity in seen:
            continue
        seen.add(identity)
        unique_schedules.append(schedule)

    return unique_schedules


def _get_women_priority_assignment(user, schedule, requested_seats, occupied_seats):
    return requested_seats, None


def _should_track_favorite_bus(user):
    return bool(
        getattr(user, "is_authenticated", False)
        and getattr(user, "role", None) == "user"
    )


def _touch_favorite_bus_view(user, bus):
    if not _should_track_favorite_bus(user) or not bus:
        return None

    favorite_bus, created = FavoriteBus.objects.get_or_create(
        user=user,
        bus=bus,
        defaults={
            "view_count": 1,
            "last_viewed_at": timezone.now(),
        },
    )
    if not created:
        favorite_bus.view_count = int(favorite_bus.view_count or 0) + 1
        favorite_bus.last_viewed_at = timezone.now()
        favorite_bus.save(update_fields=["view_count", "last_viewed_at", "updated_at"])
    return favorite_bus


def _get_favorite_bus_payload(user, bus):
    if not _should_track_favorite_bus(user) or not bus:
        return {
            "is_favorite": False,
            "view_count": 0,
        }

    favorite_bus = FavoriteBus.objects.filter(user=user, bus=bus).select_related(
        "bus",
        "bus__route",
    ).first()
    if not favorite_bus:
        return {
            "is_favorite": False,
            "view_count": 0,
        }

    payload = FavoriteBusSerializer(favorite_bus).data
    payload["is_favorite"] = True
    return payload


@lru_cache(maxsize=1)
def _load_dataset_place_options():
    places = set()
    dataset_root = Path(getattr(settings, "DATASET_PATH", ""))
    dataset_file = dataset_root / "indian_bus_fare_dataset.csv"

    if not dataset_file.exists():
        logger.warning("Dataset place options file not found: %s", dataset_file)
        return tuple()

    try:
        with dataset_file.open("r", encoding="utf-8-sig", newline="") as dataset_handle:
            reader = csv.DictReader(dataset_handle)
            for row in reader:
                for column_name in ("Source", "Destination"):
                    value = str(row.get(column_name) or "").strip()
                    if value and value.lower() != "unknown":
                        places.add(value)
    except Exception as exc:
        logger.error("Failed to load place options from dataset: %s", exc)
        return tuple()

    return tuple(sorted(places, key=lambda item: item.lower()))


def _get_place_options():
    places = set(_load_dataset_place_options())
    for source, destination in Route.objects.filter(is_active=True).values_list("source", "destination"):
        source_value = str(source or "").strip()
        destination_value = str(destination or "").strip()
        if source_value:
            places.add(source_value)
        if destination_value:
            places.add(destination_value)
    return sorted(places, key=lambda item: item.lower())


class PlaceOptionsView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        query = str(request.query_params.get("q") or "").strip().lower()
        places = _get_place_options()
        if query:
            places = [place for place in places if query in place.lower()]

        limit = request.query_params.get("limit")
        if limit:
            try:
                places = places[: max(int(limit), 0)]
            except (TypeError, ValueError):
                pass

        return Response(
            {
                "places": places,
                "count": len(places),
                "query": query,
            }
        )


def _create_bus_agency_for_user_from_request(user, request):
    if getattr(user, "role", "") != "bus_owner":
        return None

    company_name = request.data.get("company_name") or f"{user.first_name}'s Agency"
    business_address = (
        request.data.get("business_address")
        or request.data.get("state")
        or "Update address in profile"
    )

    agency, _ = BusAgency.objects.get_or_create(
        owner=user,
        defaults={
            "name": company_name,
            "contact_email": user.email,
            "contact_phone": user.phone or "",
            "address": business_address,
        },
    )
    return agency


def _ensure_bus_agency_for_user(user, request_data=None):
    if getattr(user, "role", "") != "bus_owner":
        return None

    existing_agency = _get_agency_for_user(user)
    if existing_agency:
        return existing_agency

    request_data = request_data or {}
    company_name = (
        request_data.get("company_name")
        or request_data.get("agency_name")
        or request_data.get("operator_name")
        or f"{(user.first_name or user.username or 'Operator').strip()}'s Agency"
    )
    business_address = (
        request_data.get("business_address")
        or request_data.get("state")
        or "Update address in profile"
    )

    agency, _ = BusAgency.objects.get_or_create(
        owner=user,
        defaults={
            "name": company_name,
            "contact_email": user.email,
            "contact_phone": user.phone or "",
            "address": business_address,
        },
    )
    return agency


def _resolve_bus_queryset_for_user(user):
    if _is_admin_user(user):
        return Bus.objects.all()
    agency = _get_agency_for_user(user)
    if not agency:
        return Bus.objects.none()
    return Bus.objects.filter(agency=agency)


def _get_bus_from_identifier(bus_id, queryset=None):
    base_queryset = queryset if queryset is not None else Bus.objects.all()
    if len(str(bus_id)) < 20:
        return base_queryset.get(bus_number=bus_id)
    return base_queryset.get(id=bus_id)


def _get_route_stop_queryset(route, bus=None):
    if bus is not None:
        bus_specific = Stop.objects.filter(route=route, bus=bus, is_active=True).order_by(
            "sequence_order", "name"
        )
        if bus_specific.exists():
            return bus_specific

    return Stop.objects.filter(route=route, bus__isnull=True, is_active=True).order_by(
        "sequence_order", "name"
    )


def _auto_generate_seats(bus):
    """Create a standard seat inventory for a newly added bus.

    Seats are generated with geometry only. Women-safety pink seats are applied
    dynamically at booking time when a female passenger books a seat.
    """
    total = int(bus.total_seats or 40)
    seats_per_row = 4
    seat_letters = ["A", "B", "C", "D"]
    seat_objects = []
    for i in range(1, total + 1):
        row = ((i - 1) // seats_per_row) + 1
        col = ((i - 1) % seats_per_row) + 1
        seat_number = f"{row}{seat_letters[col - 1]}"
        
        # Determine if seat is window or aisle based on 2+2 layout
        # Col 1 (Window) | Col 2 (Aisle) || Aisle || Col 3 (Aisle) | Col 4 (Window)
        is_window = col == 1 or col == 4
        is_aisle = col == 2 or col == 3
        
        seat_objects.append(
            Seat(
                bus=bus,
                seat_number=seat_number,
                seat_label=seat_number,
                row_number=row,
                column_number=col,
                deck="single",
                seat_type="standard",
                is_pink_seat=False,
                is_window=is_window,
                is_aisle=is_aisle,
                is_active=True,
            )
        )
    Seat.objects.bulk_create(seat_objects, ignore_conflicts=True)


def _ensure_bus_seat_inventory(bus):
    if not bus:
        return
    if not Seat.objects.filter(bus=bus, is_active=True).exists():
        _auto_generate_seats(bus)


def _get_occupied_seats(schedule):
    occupied_seats = set()
    bookings = Booking.objects.filter(
        schedule=schedule,
        booking_status__in=["confirmed", "pending"],
    )
    for booking in bookings:
        occupied_seats.update(_normalize_seat_numbers(booking.seat_numbers))
    return sorted(occupied_seats, key=_seat_sort_key)


def _get_route_service_weekdays(route):
    frequency = str(getattr(route, "frequency", "") or "Daily").strip().lower()
    if not frequency or "daily" in frequency:
        return set(range(7))
    if "weekdays" in frequency:
        return {0, 1, 2, 3, 4}
    if "weekends" in frequency:
        return {5, 6}

    day_lookup = {
        "mon": 0,
        "tue": 1,
        "wed": 2,
        "thu": 3,
        "fri": 4,
        "sat": 5,
        "sun": 6,
    }
    tokens = []
    for chunk in frequency.replace("/", ",").replace("&", ",").split(","):
        tokens.extend(part.strip() for part in chunk.split() if part.strip())
    weekdays = {day_lookup[token[:3]] for token in tokens if token[:3] in day_lookup}
    return weekdays or set(range(7))


def _build_schedule_window_for_route(route, service_date):
    if not route:
        return None, None

    departure_time = getattr(route, "departure_time", None)
    arrival_time = getattr(route, "arrival_time", None)
    duration_hours = float(getattr(route, "duration", 0) or 0)
    duration_delta = timedelta(minutes=max(int(round(duration_hours * 60)), 0))
    current_tz = timezone.get_current_timezone()

    if departure_time:
        departure_dt = timezone.make_aware(
            datetime.combine(service_date, departure_time),
            current_tz,
        )
    else:
        departure_dt = None

    if arrival_time:
        arrival_dt = timezone.make_aware(
            datetime.combine(service_date, arrival_time),
            current_tz,
        )
    else:
        arrival_dt = None

    if departure_dt and arrival_dt:
        if arrival_dt <= departure_dt:
            arrival_dt += timedelta(days=1)
        return departure_dt, arrival_dt

    if not duration_delta:
        return None, None

    if departure_dt:
        return departure_dt, departure_dt + duration_delta

    if arrival_dt:
        departure_dt = arrival_dt - duration_delta
        return departure_dt, arrival_dt

    return None, None


def _sync_bus_search_schedules(bus, days_ahead=90):
    route = getattr(bus, "route", None)
    if not bus or not route or not bus.is_active or not route.is_active:
        return 0

    start_date = timezone.localdate()
    end_date = start_date + timedelta(days=max(int(days_ahead or 1), 1) - 1)
    service_weekdays = _get_route_service_weekdays(route)
    base_price = bus.per_person_charge or route.base_fare or Decimal("0")
    total_seats = max(int(bus.total_seats or 0), 0)

    existing_schedules = {
        schedule.departure_time.date(): schedule
        for schedule in BusSchedule.objects.filter(
            bus=bus,
            is_active=True,
            departure_time__date__gte=start_date,
            departure_time__date__lte=end_date,
        )
    }

    schedules_created = 0
    total_days = (end_date - start_date).days + 1
    for offset in range(total_days):
        service_date = start_date + timedelta(days=offset)
        if service_date.weekday() not in service_weekdays:
            continue

        departure_dt, arrival_dt = _build_schedule_window_for_route(route, service_date)
        if not departure_dt or not arrival_dt:
            continue

        existing_schedule = existing_schedules.get(departure_dt.date())
        if existing_schedule:
            occupied_count = len(_get_occupied_seats(existing_schedule))
            target_available = max(total_seats - occupied_count, 0)
            updates = []
            if existing_schedule.departure_time != departure_dt:
                existing_schedule.departure_time = departure_dt
                updates.append("departure_time")
            if existing_schedule.arrival_time != arrival_dt:
                existing_schedule.arrival_time = arrival_dt
                updates.append("arrival_time")
            if existing_schedule.base_price != base_price:
                existing_schedule.base_price = base_price
                updates.append("base_price")
            if existing_schedule.available_seats != target_available:
                existing_schedule.available_seats = target_available
                updates.append("available_seats")
            if updates:
                existing_schedule.save(update_fields=updates + ["updated_at"])
            continue

        BusSchedule.objects.create(
            bus=bus,
            departure_time=departure_dt,
            arrival_time=arrival_dt,
            available_seats=total_seats,
            base_price=base_price,
            is_active=True,
        )
        schedules_created += 1

    return schedules_created


def _sync_buses_for_searchability(buses, days_ahead=90):
    synced = 0
    for bus in buses.select_related("route"):
        synced += _sync_bus_search_schedules(bus, days_ahead=days_ahead)
    return synced


def _sync_membership_record(user, plan_id):
    plan = MEMBERSHIP_PLAN_DEFINITIONS.get(plan_id, {})
    membership, _ = Membership.objects.update_or_create(
        user=user,
        defaults={
            "plan_type": plan_id,
            "monthly_price": Decimal(str(plan.get("monthly_price", 0))),
            "discount_percentage": int(plan.get("discount", 0)),
            "benefits": plan.get("benefits", []),
            "status": "active",
        },
    )
    return membership


def _get_membership_plan(plan_id):
    return MEMBERSHIP_PLAN_DEFINITIONS.get(
        plan_id, MEMBERSHIP_PLAN_DEFINITIONS["regular"]
    )


def _calculate_loyalty_points(user, final_price):
    plan = _get_membership_plan(getattr(user, "membership_type", "regular"))
    multiplier = int(plan.get("loyalty_multiplier", 1) or 1)
    base_points = int(Decimal(str(final_price or 0)) / Decimal("100"))
    return max(base_points, 0) * max(multiplier, 1)


def _get_cancellation_policy(user):
    plan_id = getattr(user, "membership_type", "regular")
    plan = _get_membership_plan(plan_id)
    cancellation_refund = plan.get("cancellation_refund", {}) or {}
    return {
        "plan_id": plan_id,
        "plan_title": plan.get("title", str(plan_id).title()),
        "refund_percent": Decimal(str(cancellation_refund.get("percent", 0)))
        / Decimal("100"),
        "window_hours": Decimal(str(cancellation_refund.get("window_hours", 0))),
    }


def _create_notification_once(
    user,
    notification_type,
    title,
    message,
    dedupe_hours=6,
    dedupe_by_title_only=False,
):
    if not user:
        return None

    cutoff = timezone.now() - timedelta(hours=dedupe_hours)
    filters = {
        "user": user,
        "notification_type": notification_type,
        "title": title,
        "created_at__gte": cutoff,
    }
    if not dedupe_by_title_only:
        filters["message"] = message

    existing = Notification.objects.filter(
        **filters
    ).exists()
    if existing:
        return None

    return Notification.objects.create(
        user=user,
        notification_type=notification_type,
        title=title,
        message=message,
    )


def _get_price_change_reason_labels(price_info, requested_seats=1):
    adjustments = (
        price_info.get("price_breakdown", {}).get("adjustments", [])
        if isinstance(price_info, dict)
        else []
    )
    surge_reasons = (
        price_info.get("surge_info", {}).get("surge_reasons", [])
        if isinstance(price_info, dict)
        else []
    )
    labels = {}

    def add_label(key, label):
        labels[key] = label

    for adjustment in adjustments:
        type_text = str(adjustment.get("type", "")).lower()
        if "festival" in type_text:
            add_label("festival", "Festival Pricing")
        elif "special day" in type_text:
            add_label("special", "Special Day")
        elif "group booking" in type_text:
            add_label("group", "Group Booking Premium")
        elif "high demand" in type_text or "route demand" in type_text:
            add_label("demand", "High Demand")

    for reason in surge_reasons:
        reason_text = str(reason or "").lower()
        if "festival" in reason_text:
            add_label("festival", "Festival Pricing")
        elif "special" in reason_text or "holiday" in reason_text:
            add_label("special", "Special Day")
        elif "group booking" in reason_text:
            add_label("group", "Group Booking Premium")
        elif (
            "demand" in reason_text
            or "occupancy" in reason_text
            or "route demand" in reason_text
        ):
            add_label("demand", "High Demand")

    demand_level = str(price_info.get("demand_level", "")).lower()
    if demand_level in {"high", "very_high"}:
        add_label("demand", "High Demand")

    if int(requested_seats or 0) >= 3 and (
        "group" in labels
        or any("group booking" in str(reason or "").lower() for reason in surge_reasons)
    ):
        add_label("group", "Group Booking Premium")

    return list(labels.items())


def _extract_named_pricing_event(
    price_info,
    prefixes,
):
    adjustments = (
        price_info.get("price_breakdown", {}).get("adjustments", [])
        if isinstance(price_info, dict)
        else []
    )
    lowered_prefixes = [str(prefix).lower() for prefix in prefixes]

    for adjustment in adjustments:
        adjustment_type = str(adjustment.get("type", "") or "").strip()
        adjustment_type_lower = adjustment_type.lower()
        for prefix in lowered_prefixes:
            if adjustment_type_lower.startswith(prefix):
                if "•" in adjustment_type:
                    return adjustment_type.split("•", 1)[1].strip()
                return adjustment_type
    return ""


def _notify_user_about_early_booking_window(
    user,
    schedule,
    price_info,
    requested_seats=1,
):
    if not getattr(user, "is_authenticated", False) or not schedule:
        return None

    days_until_departure = max(
        (timezone.localtime(schedule.departure_time).date() - timezone.localdate()).days,
        0,
    )
    if days_until_departure < 7:
        return None

    reason_labels = dict(_get_price_change_reason_labels(price_info, requested_seats))
    event_label = None
    event_name = ""
    if "festival" in reason_labels:
        event_label = "festival"
        event_name = _extract_named_pricing_event(price_info, ["festival pricing"])
    elif "special" in reason_labels:
        event_label = "special"
        event_name = _extract_named_pricing_event(price_info, ["special day pricing"])
    elif "demand" in reason_labels:
        event_label = "demand"

    if not event_label:
        return None

    route = getattr(schedule.bus, "route", None)
    if not route:
        return None

    final_price = Decimal(str(price_info.get("final_price") or 0))
    travel_time = timezone.localtime(schedule.departure_time)
    route_label = f"{route.source} to {route.destination}"

    if event_label == "festival":
        title = (
            f"Book Early Before Festival Rush • {route_label} • "
            f"{travel_time.date().isoformat()}"
        )
        message = (
            f"You are viewing this trip {days_until_departure} days before travel. "
            f"Current fare is INR {final_price:.2f}. "
            f"Booking earlier before {event_name or 'the festival rush'} can help you "
            "avoid higher last-minute prices."
        )
    elif event_label == "special":
        title = (
            f"Book Early Before Holiday Demand • {route_label} • "
            f"{travel_time.date().isoformat()}"
        )
        message = (
            f"You are viewing this trip {days_until_departure} days before travel. "
            f"Current fare is INR {final_price:.2f}. "
            f"Demand may rise closer to {event_name or 'that special travel day'}, "
            "so booking now can help lock a better fare."
        )
    else:
        title = (
            f"Book Early Before Demand Spike • {route_label} • "
            f"{travel_time.date().isoformat()}"
        )
        message = (
            f"You are viewing this trip {days_until_departure} days before travel. "
            f"Current fare is INR {final_price:.2f}. "
            "Demand is building on this route, and fares can increase closer to departure."
        )

    return _create_notification_once(
        user,
        "price_drop",
        title,
        message,
        dedupe_hours=24,
        dedupe_by_title_only=True,
    )


def _notify_user_about_price_change(
    user,
    schedule,
    price_info,
    requested_seats=1,
):
    if not getattr(user, "is_authenticated", False) or not schedule:
        return []

    try:
        base_price = Decimal(str(price_info.get("base_price") or 0))
        final_price = Decimal(str(price_info.get("final_price") or 0))
    except Exception:
        return []

    if final_price <= base_price:
        return []

    reason_labels = _get_price_change_reason_labels(price_info, requested_seats)
    if not reason_labels:
        return []

    route = getattr(schedule.bus, "route", None)
    if not route:
        return []

    travel_time = timezone.localtime(schedule.departure_time)
    route_label = f"{route.source} to {route.destination}"
    fare_change = final_price - base_price
    created_notifications = []

    for reason_key, reason_label in reason_labels:
        title = f"{reason_label} Alert • {route_label} • {travel_time.date().isoformat()}"
        if reason_key == "festival":
            message = (
                f"{reason_label} is active for {route_label} on "
                f"{travel_time.strftime('%d %b %Y, %I:%M %p')}. "
                f"Live fare is INR {final_price:.2f}, which is INR {fare_change:.2f} "
                "above the base fare."
            )
        elif reason_key == "group":
            message = (
                f"{reason_label} is active for your {requested_seats}-seat selection on "
                f"{route_label} for {travel_time.strftime('%d %b %Y, %I:%M %p')}. "
                f"Live fare is INR {final_price:.2f}, which is INR {fare_change:.2f} "
                "above the base fare."
            )
        else:
            message = (
                f"{reason_label} is currently affecting {route_label} on "
                f"{travel_time.strftime('%d %b %Y, %I:%M %p')}. "
                f"Live fare is INR {final_price:.2f}, which is INR {fare_change:.2f} "
                "above the base fare."
            )

        notification = _create_notification_once(
            user,
            "high_demand",
            title,
            message,
            dedupe_hours=12,
            dedupe_by_title_only=True,
        )
        if notification:
            created_notifications.append(notification)

    return created_notifications


def _resolve_live_schedule_for_bus(bus, reference_time=None):
    if bus is None:
        return None

    reference_time = reference_time or timezone.now()
    schedules = BusSchedule.objects.filter(bus=bus, is_active=True).order_by(
        "departure_time"
    )

    active_schedule = schedules.filter(
        departure_time__lte=reference_time,
        arrival_time__gte=reference_time,
    ).first()
    if active_schedule:
        return active_schedule

    nearest_schedule = schedules.filter(
        departure_time__gte=reference_time - timedelta(hours=6),
        departure_time__lte=reference_time + timedelta(hours=18),
    ).first()
    if nearest_schedule:
        return nearest_schedule

    return schedules.order_by("-departure_time").first()


def _get_owner_schedule_queryset(request, upcoming_only=False):
    schedules = BusSchedule.objects.select_related(
        "bus",
        "bus__route",
        "bus__agency",
    ).filter(
        is_active=True,
        bus__is_active=True,
    )

    if _is_admin_user(request.user) and request.GET.get("agency_id"):
        schedules = schedules.filter(bus__agency_id=request.GET.get("agency_id"))
    elif not _is_admin_user(request.user):
        agency = _get_agency_for_user(request.user)
        if not agency:
            return BusSchedule.objects.none()
        schedules = schedules.filter(bus__agency=agency)

    if upcoming_only:
        schedules = schedules.filter(departure_time__gte=timezone.now())

    return schedules.order_by("departure_time", "bus__bus_number")


def _notify_passengers_for_stop_update(stop):
    if not stop.bus_id:
        return {"schedule_id": None, "notified_users": 0}

    schedule = _resolve_live_schedule_for_bus(stop.bus)
    if not schedule:
        return {"schedule_id": None, "notified_users": 0}

    route = schedule.bus.route
    final_stop = (
        _get_route_stop_queryset(stop.route, stop.bus)
        .order_by("-sequence_order")
        .first()
    )
    is_final_stop = bool(final_stop and final_stop.id == stop.id)

    if stop.status == "reached":
        notification_type = "location_reminder"
        if is_final_stop:
            title = f"Bus arrived at {stop.name}"
            message = (
                f"Your bus {schedule.bus.bus_number} has reached the final stop "
                f"{stop.name} on the {route.source} to {route.destination} trip."
            )
        else:
            title = f"Bus reached {stop.name}"
            message = (
                f"Your bus {schedule.bus.bus_number} has reached {stop.name}. "
                f"Stay ready for your boarding or drop point."
            )
    elif stop.status == "delayed":
        notification_type = "trip_update"
        title = f"Delay reported near {stop.name}"
        message = (
            f"Your bus {schedule.bus.bus_number} reported a delay around {stop.name}. "
            "Please check upcoming trip updates."
        )
    else:
        notification_type = "trip_update"
        title = f"Trip update for {stop.name}"
        message = (
            f"Your bus {schedule.bus.bus_number} has a route update for stop "
            f"{stop.name}: {stop.status}."
        )

    notified_users = 0
    booking_users = (
        Booking.objects.filter(schedule=schedule, booking_status="confirmed")
        .select_related("user")
        .values_list("user_id", flat=True)
        .distinct()
    )
    for user_id in booking_users:
        user = User.objects.filter(id=user_id).first()
        if _create_notification_once(
            user,
            notification_type,
            title,
            message,
            dedupe_hours=3,
        ):
            notified_users += 1

    return {"schedule_id": str(schedule.id), "notified_users": notified_users}


def _build_pricing_preview(schedule, user=None, pricing_context=None):
    pricing_service = DynamicPricingService()
    try:
        return pricing_service.calculate_dynamic_price(
            str(schedule.id),
            user,
            pricing_context=pricing_context,
        )
    except Exception as exc:
        logger.warning(
            "Falling back to base pricing for schedule %s: %s", schedule.id, exc
        )
        occupancy_rate = schedule.occupancy_rate
        return {
            "schedule_id": str(schedule.id),
            "base_price": float(schedule.base_price),
            "predicted_price": float(schedule.base_price),
            "final_price": float(schedule.base_price),
            "demand_level": "unknown",
            "occupancy_rate": occupancy_rate,
            "seats_remaining": schedule.available_seats,
            "price_breakdown": {
                "base_price": float(schedule.base_price),
                "final_price": float(schedule.base_price),
                "total_discount": 0.0,
                "adjustments": [],
            },
            "confidence": 0.0,
            "discounts": {},
            "surge_info": {
                "is_surge_active": False,
                "surge_multiplier": 1.0,
                "surge_reasons": [],
            },
            "price_trend": {
                "trend": "stable",
                "change_percentage": 0.0,
                "average_price": float(schedule.base_price),
            },
        }


class AuthViewSet(viewsets.ViewSet):
    """Authentication endpoints"""

    permission_classes = [permissions.AllowAny]

    def create(self, request):
        """Register a new user"""
        serializer = UserRegistrationSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            _create_bus_agency_for_user_from_request(user, request)
            refresh = RefreshToken.for_user(user)

            return Response(
                {
                    "user": UserProfileSerializer(user).data,
                    "refresh": str(refresh),
                    "access": str(refresh.access_token),
                    "message": "User registered successfully",
                },
                status=status.HTTP_201_CREATED,
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)




@method_decorator(csrf_exempt, name='dispatch')
class LoginView(APIView):
    """Login endpoint"""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = UserLoginSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.validated_data["user"]
            login(request, user)
            refresh = RefreshToken.for_user(user)

            return Response(
                {
                    "user": UserProfileSerializer(user).data,
                    "refresh": str(refresh),
                    "access": str(refresh.access_token),
                    "message": "Login successful",
                }
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@method_decorator(csrf_exempt, name='dispatch')
class RegisterView(APIView):
    """Registration endpoint"""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = UserRegistrationSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            _create_bus_agency_for_user_from_request(user, request)

            refresh = RefreshToken.for_user(user)
            return Response(
                {
                    "user": UserProfileSerializer(user).data,
                    "refresh": str(refresh),
                    "access": str(refresh.access_token),
                    "message": "Registration successful",
                },
                status=status.HTTP_201_CREATED,
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@method_decorator(csrf_exempt, name='dispatch')
class LogoutView(APIView):
    """Logout endpoint"""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        try:
            refresh_token = request.data.get("refresh")
            if refresh_token:
                token = RefreshToken(refresh_token)
                token.blacklist()

            logout(request)
            return Response({"message": "Logout successful"})
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


@method_decorator(csrf_exempt, name='dispatch')
class ProfileUpdateView(APIView):
    """Profile update endpoint"""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        """Get user profile"""
        serializer = UserProfileSerializer(request.user)
        return Response(serializer.data)

    def patch(self, request):
        """Update user profile"""
        serializer = UserProfileSerializer(request.user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class RefreshTokenView(APIView):
    """Refresh JWT token"""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        try:
            refresh_token = request.data.get("refresh")
            if not refresh_token:
                return Response(
                    {"error": "Refresh token required"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            token = RefreshToken(refresh_token)
            access_token = str(token.access_token)

            return Response({"access": access_token})
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class ScheduleDetailView(APIView):
    """Get schedule details and occupied seats"""

    permission_classes = [permissions.AllowAny]

    def get(self, request, schedule_id):
        try:
            requested_schedule = BusSchedule.objects.select_related(
                "bus",
                "bus__agency",
                "bus__route",
            ).get(id=schedule_id)
            schedule = requested_schedule
            resolved_from_finished_schedule = False

            if schedule.arrival_time <= timezone.now():
                live_schedule = _resolve_live_schedule_for_bus(schedule.bus)
                if (
                    live_schedule
                    and str(live_schedule.id) != str(schedule.id)
                    and live_schedule.is_active
                    and live_schedule.arrival_time >= timezone.now()
                ):
                    schedule = (
                        BusSchedule.objects.select_related(
                            "bus",
                            "bus__agency",
                            "bus__route",
                        ).get(id=live_schedule.id)
                    )
                    resolved_from_finished_schedule = True

            _touch_favorite_bus_view(request.user, schedule.bus)
            serializer = BusScheduleSerializer(schedule)
            data = serializer.data
            _ensure_bus_seat_inventory(schedule.bus)
            occupied_seats = _get_occupied_seats(schedule)
            dynamic_women_only_seats = _get_dynamic_women_only_seat_map(
                schedule,
                occupied_seats=occupied_seats,
            )
            route_stops = _get_route_stop_queryset(schedule.bus.route, schedule.bus)
            seat_queryset = Seat.objects.filter(bus=schedule.bus, is_active=True).order_by(
                "row_number",
                "column_number",
                "seat_number",
            )
            pricing_preview = _build_pricing_preview(
                schedule,
                _get_pricing_user(request),
                pricing_context={
                    "requested_seats": _coerce_positive_int(
                        request.query_params.get("passengers", 1),
                        default=1,
                    )
                },
            )
            if request.user.is_authenticated:
                _notify_user_about_price_change(
                    request.user,
                    schedule,
                    pricing_preview,
                    requested_seats=_coerce_positive_int(
                        request.query_params.get("passengers", 1),
                        default=1,
                    ),
                )
                _notify_user_about_early_booking_window(
                    request.user,
                    schedule,
                    pricing_preview,
                    requested_seats=_coerce_positive_int(
                        request.query_params.get("passengers", 1),
                        default=1,
                    ),
                )

            # Identify which seats belong to women to enable pink coloring for occupied seats
            woman_occupied_seats = set()
            active_bookings = Booking.objects.filter(
                schedule=schedule,
                booking_status__in=["confirmed", "pending", "completed"],
            ).select_related("user")
            woman_occupied_seat_map = _get_woman_occupied_seat_map(
                schedule,
                active_bookings=active_bookings,
            )
            woman_occupied_seats.update(woman_occupied_seat_map.keys())
            dynamic_women_source_seats = set()
            for protected_info in dynamic_women_only_seats.values():
                for source_seat in _normalize_seat_numbers(
                    protected_info.get("source_seats", [])
                ):
                    dynamic_women_source_seats.add(source_seat)
            woman_occupied_seats.update(dynamic_women_source_seats)

            seat_map = []
            for seat in seat_queryset:
                seat_data = SeatSerializer(seat).data
                is_occupied_flag = seat.seat_number in occupied_seats
                is_woman_occ = seat.seat_number in woman_occupied_seats
                is_dyn_women = seat.seat_number in dynamic_women_only_seats

                is_any_pink = is_dyn_women or (seat.seat_number in woman_occupied_seats)
                # Determine if the current user is male (unauthenticated = treat as male)
                request_user_gender = str(getattr(request.user, "gender", "") or "").lower() if request.user.is_authenticated else "male"
                is_male_user = request_user_gender != "female"
                passenger_visible_seat_type = seat.seat_type

                seat_data["is_occupied"] = is_occupied_flag
                seat_data["is_woman_occupied"] = is_woman_occ
                seat_data["is_pink_seat"] = is_any_pink
                seat_data["seat_type"] = "ladies_only" if is_any_pink else passenger_visible_seat_type
                seat_data["is_dynamic_women_only"] = is_dyn_women

                # male_restricted: only live nearby protected seats for male passengers
                seat_data["male_restricted"] = (
                    is_dyn_women and not is_occupied_flag and is_male_user
                )
                seat_data["restriction_reason"] = ""

                if is_dyn_women:
                    reason = dynamic_women_only_seats[seat.seat_number]["reason"]
                    seat_data["women_only_reason"] = reason
                    if not is_occupied_flag:
                        seat_data["restriction_reason"] = (
                            "This seat is reserved for women passengers because "
                            "a female traveller is seated nearby. Male passengers "
                            "cannot book this seat."
                        )
                elif seat.seat_number in woman_occupied_seats:
                    seat_data["women_only_reason"] = (
                        woman_occupied_seat_map.get(seat.seat_number, {}).get("reason")
                        or "Seat booked by a female passenger"
                    )
                seat_map.append(seat_data)

            data["occupied_seats"] = occupied_seats
            data["pricing_preview"] = pricing_preview
            data["current_price"] = pricing_preview.get("final_price", data.get("base_price"))
            data["stops"] = StopSerializer(route_stops, many=True).data
            data["seat_map"] = seat_map
            data["seat_inventory_configured"] = seat_queryset.exists()
            data["available_services"] = schedule.bus.amenities
            pink_seat_numbers = [
                seat["seat_number"] for seat in seat_map if seat.get("is_pink_seat")
            ]
            data["women_priority"] = {
                "pink_seat_count": len(pink_seat_numbers),
                "is_available": len(pink_seat_numbers) > 0,
                "pink_seat_numbers": pink_seat_numbers,
                "booked_women_seat_numbers": sorted(
                    woman_occupied_seats,
                    key=_seat_sort_key,
                ),
                "dynamic_pink_seat_numbers": sorted(
                    dynamic_women_only_seats.keys(),
                    key=_seat_sort_key,
                ),
            }
            data["favorite_bus"] = _get_favorite_bus_payload(request.user, schedule.bus)
            if request.user.is_authenticated:
                saved_route = SavedRoute.objects.filter(
                    user=request.user,
                    source__iexact=schedule.bus.route.source,
                    destination__iexact=schedule.bus.route.destination,
                ).first()
                data["saved_route"] = (
                    _build_saved_route_payload(saved_route) if saved_route else None
                )
            else:
                data["saved_route"] = None

            data["requested_schedule_id"] = str(schedule_id)
            data["resolved_from_finished_schedule"] = resolved_from_finished_schedule

            return Response(data)

        except BusSchedule.DoesNotExist:
            return Response({"error": "Schedule not found"}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.error(f"Error in ScheduleDetailView: {str(e)}")
            return Response({"error": "Internal server error"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class SearchBusesView(APIView):

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = SearchRequestSerializer(data=request.data)
        if serializer.is_valid():
            source = serializer.validated_data["source"]
            destination = serializer.validated_data["destination"]
            travel_date = serializer.validated_data["travel_date"]
            passengers = serializer.validated_data["passengers"]

            try:
                # Find routes matching source and destination
                routes = Route.objects.filter(
                    source__icontains=source,
                    destination__icontains=destination,
                    is_active=True,
                )

                if not routes.exists():
                    return Response(
                        {
                            "message": "No routes found for the given source and destination",
                            "buses": [],
                        },
                        status=status.HTTP_404_NOT_FOUND,
                    )

                # Get schedules for the travel date
                def get_schedules():
                    query = BusSchedule.objects.filter(
                        bus__route__in=routes,
                        departure_time__date=travel_date,
                        available_seats__gte=passengers,
                        is_active=True,
                    )
                    if travel_date == timezone.localdate():
                        query = query.filter(arrival_time__gte=timezone.now())
                    return (
                        query
                        .select_related("bus", "bus__agency", "bus__route")
                        .order_by("departure_time")
                    )

                def get_rollover_schedules():
                    now = timezone.now()
                    return (
                        BusSchedule.objects.filter(
                            bus__route__in=routes,
                            arrival_time__gte=now,
                            departure_time__lte=now + timedelta(hours=12),
                            available_seats__gte=passengers,
                            is_active=True,
                        )
                        .select_related("bus", "bus__agency", "bus__route")
                        .order_by("departure_time")
                    )

                schedules = get_schedules()

                if not schedules.exists():
                    searchable_buses = Bus.objects.filter(
                        route__in=routes,
                        is_active=True,
                        route__is_active=True,
                    )
                    _sync_buses_for_searchability(searchable_buses)
                    schedules = get_schedules()

                if not schedules.exists() and travel_date == timezone.localdate():
                    schedules = get_rollover_schedules()

                if not schedules.exists():
                    return Response(
                        {
                            "message": "No schedules available for the selected date.",
                            "buses": [],
                        },
                        status=status.HTTP_404_NOT_FOUND,
                    )

                unique_schedules = _dedupe_schedule_results(list(schedules))

                # Serialize schedules
                pricing_user = _get_pricing_user(request)
                buses = []
                for schedule in unique_schedules:
                    _ensure_bus_seat_inventory(schedule.bus)
                    bus_data = BusScheduleSerializer(schedule).data
                    price_info = _build_pricing_preview(
                        schedule,
                        pricing_user,
                        pricing_context={"requested_seats": passengers},
                    )
                    if pricing_user:
                        _notify_user_about_price_change(
                            pricing_user,
                            schedule,
                            price_info,
                            requested_seats=passengers,
                        )
                        _notify_user_about_early_booking_window(
                            pricing_user,
                            schedule,
                            price_info,
                            requested_seats=passengers,
                        )
                    booked_women_seats = set(_get_woman_occupied_seat_map(schedule).keys())
                    dynamic_pink_seats = set(
                        _get_dynamic_women_only_seat_map(
                            schedule,
                            occupied_seats=_get_occupied_seats(schedule),
                        ).keys()
                    )
                    pink_seat_numbers = sorted(
                        booked_women_seats.union(dynamic_pink_seats),
                        key=_seat_sort_key,
                    )
                    bus_data["pricing_preview"] = price_info
                    bus_data["current_price"] = price_info.get(
                        "final_price", bus_data.get("base_price")
                    )
                    bus_data["demand_level"] = price_info.get("demand_level")
                    bus_data["stops_count"] = _get_route_stop_queryset(
                        schedule.bus.route,
                        schedule.bus,
                    ).count()
                    dynamic_source_seats = set()
                    for protected_info in _get_dynamic_women_only_seat_map(
                        schedule,
                        occupied_seats=_get_occupied_seats(schedule),
                    ).values():
                        for source_seat in _normalize_seat_numbers(
                            protected_info.get("source_seats", [])
                        ):
                            dynamic_source_seats.add(source_seat)
                    pink_seat_numbers = sorted(
                        booked_women_seats.union(dynamic_pink_seats).union(dynamic_source_seats),
                        key=_seat_sort_key,
                    )
                    bus_data["women_priority"] = {
                        "pink_seat_count": len(pink_seat_numbers),
                        "is_available": len(pink_seat_numbers) > 0,
                        "pink_seat_numbers": pink_seat_numbers,
                        "booked_women_seat_numbers": sorted(
                            booked_women_seats.union(dynamic_source_seats),
                            key=_seat_sort_key,
                        ),
                        "dynamic_pink_seat_numbers": sorted(
                            dynamic_pink_seats,
                            key=_seat_sort_key,
                        ),
                    }
                    if request.user.is_authenticated:
                        saved_route = SavedRoute.objects.filter(
                            user=request.user,
                            source__iexact=schedule.bus.route.source,
                            destination__iexact=schedule.bus.route.destination,
                        ).first()
                        bus_data["saved_route"] = {
                            "id": str(saved_route.id),
                            "is_saved": True,
                        } if saved_route else {"is_saved": False}
                    else:
                        bus_data["saved_route"] = {"is_saved": False}
                    bus_data["favorite_bus"] = _get_favorite_bus_payload(
                        request.user,
                        schedule.bus,
                    )
                    buses.append(bus_data)

                return Response(
                    {
                        "message": f"Found {len(unique_schedules)} buses",
                        "search_criteria": {
                            "source": source,
                            "destination": destination,
                            "travel_date": travel_date,
                            "passengers": passengers,
                        },
                        "buses": buses,
                    }
                )

            except Exception as e:
                logger.error(f"Error searching buses: {str(e)}")
                return Response(
                    {"error": "Internal server error"},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class CalculatePriceView(APIView):
    """Calculate dynamic price endpoint"""

    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def post(self, request):
        serializer = PricingRequestSerializer(data=request.data)
        if serializer.is_valid():
            schedule_id = serializer.validated_data["schedule_id"]
            user_id = serializer.validated_data.get("user_id")

            try:
                # Get user if provided
                user = None
                if user_id and request.user.is_authenticated:
                    user = User.objects.get(id=user_id)
                elif request.user.is_authenticated:
                    user = request.user

                # Calculate dynamic price
                pricing_service = DynamicPricingService()
                price_info = pricing_service.calculate_dynamic_price(schedule_id, user)

                # Serialize response
                response_serializer = PricingResponseSerializer(data=price_info)
                if response_serializer.is_valid():
                    return Response(response_serializer.data)
                else:
                    return Response(price_info)

            except BusSchedule.DoesNotExist:
                return Response(
                    {"error": "Invalid schedule ID"}, status=status.HTTP_404_NOT_FOUND
                )
            except Exception as e:
                logger.error(f"Error calculating price: {str(e)}")
                return Response(
                    {"error": "Internal server error"},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class CreateBookingView(APIView):
    """Create booking endpoint"""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = CreateBookingSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        try:
            schedule_id = serializer.validated_data["schedule_id"]
            seat_numbers = _normalize_seat_numbers(
                serializer.validated_data["seat_numbers"]
            )
            passenger_gender = serializer.validated_data.get("passenger_gender")

            with transaction.atomic():
                schedule = (
                    BusSchedule.objects.select_for_update()
                    .select_related("bus", "bus__agency", "bus__route")
                    .get(id=schedule_id)
                )
                _ensure_bus_seat_inventory(schedule.bus)

                current_time = timezone.now()

                if not schedule.is_active:
                    return Response(
                        {
                            "error": "This bus schedule is inactive and cannot be booked",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if schedule.arrival_time <= current_time:
                    return Response(
                        {
                            "error": "This bus trip has already finished and can no longer be booked",
                            "arrival_time": schedule.arrival_time.isoformat(),
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if schedule.available_seats < len(seat_numbers):
                    return Response(
                        {
                            "error": "Not enough seats available",
                            "available_seats": schedule.available_seats,
                            "requested_seats": len(seat_numbers),
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                configured_seats = Seat.objects.filter(
                    bus=schedule.bus,
                    is_active=True,
                )
                if configured_seats.exists():
                    valid_seat_numbers = set(
                        configured_seats.values_list("seat_number", flat=True)
                    )
                    invalid_seats = sorted(
                        set(seat_numbers) - valid_seat_numbers,
                        key=_seat_sort_key,
                    )
                    if invalid_seats:
                        return Response(
                            {
                                "error": "One or more seats do not exist on this bus",
                                "invalid_seats": invalid_seats,
                            },
                            status=status.HTTP_400_BAD_REQUEST,
                        )

                occupied_seats = set()
                locked_bookings = Booking.objects.select_for_update().filter(
                    schedule=schedule,
                    booking_status__in=["confirmed", "pending", "completed"],
                )
                for booking in locked_bookings:
                    occupied_seats.update(_normalize_seat_numbers(booking.seat_numbers))

                existing_protected_seat_map = _get_dynamic_women_only_seat_map(
                    schedule,
                    active_bookings=locked_bookings,
                    occupied_seats=occupied_seats,
                )

                assigned_seat_numbers, pink_assignment = _get_women_priority_assignment(
                    request.user,
                    schedule,
                    seat_numbers,
                    occupied_seats,
                )

                conflicting_seats = sorted(
                    occupied_seats.intersection(assigned_seat_numbers),
                    key=_seat_sort_key,
                )
                if conflicting_seats:
                    return Response(
                        {
                            "error": "Some seats are no longer available",
                            "conflicting_seats": conflicting_seats,
                        },
                        status=status.HTTP_409_CONFLICT,
                    )

                restricted_seats = _get_women_only_restricted_seats(
                    request.user,
                    assigned_seat_numbers,
                    existing_protected_seat_map,
                    schedule=schedule,
                )
                if restricted_seats:
                    return Response(
                        {
                            "error": "Selected seats are currently reserved as women-only seats",
                            "restricted_seats": restricted_seats,
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                profile_gender = str(getattr(request.user, "gender", "") or "").strip().lower()
                submitted_gender = str(passenger_gender or "").strip().lower()
                valid_genders = {"male", "female", "other"}
                if (
                    profile_gender in valid_genders
                    and submitted_gender in valid_genders
                    and submitted_gender != profile_gender
                ):
                    return Response(
                        {
                            "error": "Passenger gender must match your registered profile gender",
                            "profile_gender": profile_gender,
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                effective_gender = _get_profile_booking_gender(
                    request.user,
                    requested_gender=passenger_gender,
                )

                protected_adjacent_seats = []
                if effective_gender == "female":
                    protected_adjacent_seats = _get_adjacent_women_only_seats(
                        schedule,
                        assigned_seat_numbers,
                        occupied_seats=occupied_seats.union(set(assigned_seat_numbers)),
                        existing_protected_seat_map=existing_protected_seat_map,
                    )

                women_safety_assignment = dict(pink_assignment or {})
                if not women_safety_assignment:
                    women_safety_assignment = {"applied": False}
                women_safety_assignment["applied"] = True
                women_safety_assignment["gender"] = effective_gender
                women_safety_assignment["adjacent_protection_applied"] = bool(
                    protected_adjacent_seats
                )
                women_safety_assignment["protected_adjacent_seats"] = protected_adjacent_seats
                women_safety_assignment["protected_adjacent_seat_count"] = len(
                    protected_adjacent_seats
                )
                if protected_adjacent_seats:
                    women_safety_assignment.setdefault(
                        "adjacent_protection_reason",
                        "Nearby seats reserved as women-only for safety",
                    )

                pricing_service = DynamicPricingService()
                price_info = pricing_service.calculate_dynamic_price(
                    schedule_id,
                    request.user,
                    pricing_context={
                        "requested_seats": len(assigned_seat_numbers),
                        "seat_numbers": assigned_seat_numbers,
                    },
                )

                fraud_service = FraudDetectionService()
                booking_data = {
                    "agency": schedule.bus.agency.name,
                    "source": schedule.bus.route.source,
                    "destination": schedule.bus.route.destination,
                    "bus_type": schedule.bus.bus_type,
                    "fare_price": float(price_info["final_price"]),
                    "duration": float(schedule.bus.route.duration),
                    "total_seats": schedule.bus.total_seats,
                    "occupancy_rate": price_info["occupancy_rate"] / 100,
                    "days_until_travel": max(
                        (schedule.departure_time.date() - current_time.date()).days,
                        0,
                    ),
                    "is_peak_season": 1 if PeakDay.objects.filter(date=schedule.departure_time.date(), type="peak", is_active=True).exists() else 0,
                    "is_weekend": 1 if schedule.departure_time.weekday() >= 5 else 0,
                    "bus_comfort_level": schedule.bus.comfort_level,
                    "seat_numbers": seat_numbers,
                }

                fraud_result = fraud_service.analyze_booking(
                    booking_data,
                    request.user,
                    request.META.get("REMOTE_ADDR"),
                    request.META.get("HTTP_USER_AGENT"),
                )

                if fraud_result["is_fraud"] or fraud_result["risk_score"] > 70:
                    return Response(
                        {
                            "error": "Booking flagged for potential fraud",
                            "fraud_analysis": fraud_result,
                        },
                        status=status.HTTP_403_FORBIDDEN,
                    )

                loyalty_points = _calculate_loyalty_points(
                    request.user,
                    price_info["final_price"],
                )
                payment_method = serializer.validated_data.get("payment_method", "upi")

                booking = Booking.objects.create(
                    user=request.user,
                    booking_reference=uuid.uuid4().hex[:20],
                    schedule=schedule,
                    passenger_name=serializer.validated_data["passenger_name"],
                    passenger_email=serializer.validated_data["passenger_email"],
                    passenger_phone=serializer.validated_data["passenger_phone"],
                    seat_numbers=assigned_seat_numbers,
                    base_fare=Decimal(str(price_info["base_price"])),
                    dynamic_price=Decimal(str(price_info["final_price"])),
                    discount_amount=Decimal(
                        str(price_info["base_price"] - price_info["final_price"])
                    ),
                    final_price=Decimal(str(price_info["final_price"])),
                    pricing_context={
                        "schedule_id": str(schedule.id),
                        "base_price": float(price_info["base_price"]),
                        "final_price": float(price_info["final_price"]),
                        "demand_level": price_info.get("demand_level"),
                        "occupancy_rate": float(price_info.get("occupancy_rate", 0)),
                        "generated_at": timezone.now().isoformat(),
                        "gender": effective_gender,
                        "women_safety_assignment": women_safety_assignment,
                        "reason": price_info.get("reason"),
                    },
                    loyalty_points_earned=loyalty_points,
                    booking_status="confirmed",
                    payment_status="paid",
                )

                payment = Payment.objects.create(
                    booking=booking,
                    payment_method=payment_method,
                    transaction_id=f"TXN{uuid.uuid4().hex[:16].upper()}",
                    amount=booking.final_price,
                    is_successful=True,
                    gateway_response={
                        "status": "captured",
                        "payment_method": payment_method,
                        "captured_at": timezone.now().isoformat(),
                    },
                )

                _create_notification_once(
                    request.user,
                    "payment_success",
                    "Payment Successful",
                    (
                        f"Payment for booking {booking.booking_reference} was "
                        f"captured successfully via {payment.payment_method.replace('_', ' ').title()}."
                    ),
                    dedupe_hours=1,
                )

                schedule.available_seats -= len(seat_numbers)
                schedule.save(update_fields=["available_seats"])

                _save_route_for_user(
                    request.user,
                    schedule.bus.route.source,
                    schedule.bus.route.destination,
                    route=schedule.bus.route,
                    created_from_booking=True,
                )

            response_serializer = BookingSerializer(booking)

            return Response(
                {
                    "message": "Booking created successfully",
                    "booking": response_serializer.data,
                    "payment": PaymentSerializer(payment).data,
                    "pricing_info": price_info,
                    "fraud_analysis": fraud_result,
                    "women_safety_assignment": women_safety_assignment,
                },
                status=status.HTTP_201_CREATED,
            )

        except BusSchedule.DoesNotExist:
            return Response(
                {"error": "Invalid schedule ID"}, status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            logger.error(f"Error creating booking: {str(e)}")
            return Response(
                {"error": "Internal server error"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class BookingDetailView(APIView):
    """Booking detail endpoint"""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, booking_id):
        try:
            booking = Booking.objects.get(id=booking_id, user=request.user)
            serializer = BookingSerializer(booking)
            return Response(serializer.data)
        except Booking.DoesNotExist:
            return Response(
                {"error": "Booking not found"}, status=status.HTTP_404_NOT_FOUND
            )


class BookingCancelView(APIView):
    """Booking cancellation endpoint"""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, booking_id):
        try:
            booking = Booking.objects.select_related("schedule__bus").get(
                id=booking_id, user=request.user
            )
        except Booking.DoesNotExist:
            return Response(
                {"error": "Booking not found"}, status=status.HTTP_404_NOT_FOUND
            )

        if booking.booking_status == "cancelled":
            return Response(
                {"error": "Booking already cancelled"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        departure = booking.schedule.departure_time
        now = timezone.now()

        hours_until = Decimal((departure - now).total_seconds()) / Decimal(3600)
        cancellation_policy = _get_cancellation_policy(request.user)
        refund_percent = (
            cancellation_policy["refund_percent"]
            if hours_until >= cancellation_policy["window_hours"] and hours_until >= 0
            else Decimal("0")
        )
        refund_amount = (booking.final_price * refund_percent).quantize(Decimal("0.01"))
        cancellation_fee = (booking.final_price - refund_amount).quantize(Decimal("0.01"))
        reason = request.data.get("reason", "").strip()

        booking.booking_status = "cancelled"
        booking.payment_status = "refunded"
        booking.save(update_fields=["booking_status", "payment_status"])

        seats_to_release = len(booking.seat_numbers or [])
        if seats_to_release:
            schedule = booking.schedule
            schedule.available_seats = min(
                schedule.available_seats + seats_to_release, schedule.bus.total_seats
            )
            schedule.save(update_fields=["available_seats"])

        payment = getattr(booking, "payment", None)
        if payment:
            payment.is_successful = False
            gateway_response = payment.gateway_response or {}
            gateway_response.update(
                {
                    "refund_amount": float(refund_amount),
                    "refund_percent": float(refund_percent * 100),
                    "cancellation_reason": reason or "User cancelled the trip",
                }
            )
            payment.gateway_response = gateway_response
            payment.save(update_fields=["is_successful", "gateway_response"])

        Cancellation.objects.update_or_create(
            booking=booking,
            defaults={
                "cancelled_by": request.user,
                "reason": reason or "User cancelled the trip",
                "refund_amount": refund_amount,
                "cancellation_fee": cancellation_fee,
                "refund_percent": (refund_percent * 100).quantize(Decimal("0.01")),
                "refund_status": "processed" if payment else "initiated",
            },
        )

        points_to_reverse = min(
            max(int(booking.loyalty_points_earned or 0), 0),
            max(int(request.user.loyalty_points or 0), 0),
        )
        if points_to_reverse:
            request.user.loyalty_points = max(
                int(request.user.loyalty_points or 0) - points_to_reverse,
                0,
            )
            request.user.save(update_fields=["loyalty_points"])
            LoyaltyPoints.objects.create(
                user=request.user,
                booking=booking,
                membership=getattr(request.user, "membership", None),
                transaction_type="reversed",
                points=-points_to_reverse,
                balance_after=request.user.loyalty_points,
                description=(
                    f"Points reversed after cancellation of "
                    f"{booking.booking_reference}"
                ),
            )

        _create_notification_once(
            request.user,
            "booking_cancellation",
            "Booking Cancelled",
            (
                f"Booking {booking.booking_reference} was cancelled under the "
                f"{cancellation_policy['plan_title']} plan. Refund amount: "
                f"INR {refund_amount}."
            ),
            dedupe_hours=1,
        )

        cancellation_record = getattr(booking, "cancellation_record", None)

        return Response(
            {
                "message": "Booking cancelled successfully",
                "refund_amount": float(refund_amount),
                "cancellation_fee": float(cancellation_fee),
                "refund_percent": float(refund_percent * 100),
                "reason": reason,
                "membership_plan": cancellation_policy["plan_title"],
                "loyalty_points_reversed": points_to_reverse,
                "cancellation_reference": (
                    cancellation_record.cancellation_reference
                    if cancellation_record
                    else None
                ),
                "cancellation": (
                    CancellationSerializer(cancellation_record).data
                    if cancellation_record
                    else None
                ),
            },
            status=status.HTTP_200_OK,
        )


class FraudCheckView(APIView):
    """Fraud check endpoint"""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = FraudCheckRequestSerializer(data=request.data)
        if serializer.is_valid():
            try:
                booking_data = serializer.validated_data["booking_data"]
                user_id = serializer.validated_data.get("user_id")
                ip_address = serializer.validated_data.get("ip_address")
                user_agent = serializer.validated_data.get("user_agent")

                # Get user
                user = None
                if user_id:
                    user = User.objects.get(id=user_id)
                elif request.user.is_authenticated:
                    user = request.user

                # Perform fraud analysis
                fraud_service = FraudDetectionService()
                result = fraud_service.analyze_booking(
                    booking_data, user, ip_address, user_agent
                )

                return Response(result)

            except Exception as e:
                logger.error(f"Error in fraud check: {str(e)}")
                return Response(
                    {"error": "Internal server error"},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class NotificationListView(APIView):
    """Notifications list endpoint"""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        notifications = Notification.objects.filter(user=request.user).order_by(
            "-created_at"
        )
        serializer = NotificationSerializer(notifications, many=True)

        # Count unread notifications
        unread_count = notifications.filter(is_read=False).count()

        return Response(
            {"notifications": serializer.data, "unread_count": unread_count}
        )


class MarkNotificationReadView(APIView):
    """Mark notification as read endpoint"""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, notification_id):
        try:
            notification = Notification.objects.get(
                id=notification_id, user=request.user
            )
            notification.is_read = True
            notification.read_at = timezone.now()
            notification.save()

            return Response({"message": "Notification marked as read"})
        except Notification.DoesNotExist:
            return Response(
                {"error": "Notification not found"}, status=status.HTTP_404_NOT_FOUND
            )


class SavedRoutesView(APIView):
    """Passenger saved-route library endpoints."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        saved_routes = SavedRoute.objects.filter(user=request.user).select_related("route")
        payload = [_build_saved_route_payload(saved_route) for saved_route in saved_routes]
        return Response(
            {
                "count": len(payload),
                "saved_routes": payload,
            }
        )

    def post(self, request):
        serializer = CreateSavedRouteSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        route = serializer.validated_data.get("resolved_route")
        saved_route = _save_route_for_user(
            request.user,
            serializer.validated_data["source"],
            serializer.validated_data["destination"],
            route=route,
            created_from_booking=False,
        )
        payload = _build_saved_route_payload(saved_route)
        return Response(
            {
                "message": "Route saved successfully",
                "saved_route": payload,
            },
            status=status.HTTP_201_CREATED,
        )

    def delete(self, request, saved_route_id):
        try:
            saved_route = SavedRoute.objects.get(id=saved_route_id, user=request.user)
        except SavedRoute.DoesNotExist:
            return Response(
                {"error": "Saved route not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        saved_route.delete()
        return Response({"message": "Saved route removed successfully"})


class FavoriteBusesView(APIView):
    """Return the current passenger's tracked favorite buses."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        favorite_buses = (
            FavoriteBus.objects.filter(user=request.user)
            .select_related("bus", "bus__route", "bus__agency")
            .order_by("-view_count", "-last_viewed_at")
        )

        payload = []
        for favorite_bus in favorite_buses:
            serialized = FavoriteBusSerializer(favorite_bus).data
            live_schedule = _resolve_live_schedule_for_bus(favorite_bus.bus)
            if live_schedule and live_schedule.is_active and live_schedule.arrival_time >= timezone.now():
                pricing_preview = _build_pricing_preview(live_schedule, request.user)
                serialized["current_schedule_id"] = str(live_schedule.id)
                serialized["departure_time"] = live_schedule.departure_time.isoformat()
                serialized["arrival_time"] = live_schedule.arrival_time.isoformat()
                serialized["current_price"] = pricing_preview.get(
                    "final_price",
                    float(live_schedule.base_price),
                )
            else:
                serialized["current_schedule_id"] = None
                serialized["departure_time"] = None
                serialized["arrival_time"] = None
                serialized["current_price"] = None

            serialized["agency_name"] = (
                favorite_bus.bus.agency.name if favorite_bus.bus.agency_id else ""
            )
            serialized["bus_type"] = favorite_bus.bus.bus_type
            serialized["amenities"] = list(favorite_bus.bus.amenities or [])
            payload.append(serialized)

        return Response(
            {
                "count": len(payload),
                "top_favorite_bus": payload[0] if payload else None,
                "favorite_buses": payload,
            }
        )


class UpcomingTripsView(APIView):
    """Dedicated endpoint for a passenger's upcoming trips."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        bookings = (
            Booking.objects.select_related(
                "schedule",
                "schedule__bus",
                "schedule__bus__route",
                "schedule__bus__agency",
            )
            .filter(
                user=request.user,
                booking_status="confirmed",
                schedule__departure_time__gte=timezone.now(),
            )
            .order_by("schedule__departure_time")
        )
        serializer = BookingSerializer(bookings, many=True)
        return Response(
            {
                "count": bookings.count(),
                "upcoming_trips": serializer.data,
            }
        )


class LoyaltyPointsView(APIView):
    """Loyalty ledger and current balance endpoint."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        membership = _sync_membership_record(
            request.user,
            request.user.membership_type,
        )
        transactions = LoyaltyPoints.objects.filter(user=request.user).select_related(
            "booking",
            "membership",
        )
        return Response(
            {
                "current_balance": request.user.loyalty_points,
                "membership": MembershipSerializer(membership).data,
                "transactions": LoyaltyPointsSerializer(transactions, many=True).data,
            }
        )


class BookingViewSet(viewsets.ModelViewSet):
    """Booking viewset"""

    serializer_class = BookingSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        base_queryset = Booking.objects.select_related(
            "schedule",
            "schedule__bus",
            "schedule__bus__route",
            "user",
        ).order_by("-booking_time")

        if user.role == "bus_owner":
            agency = BusAgency.objects.filter(owner=user).first()
            if not agency:
                return Booking.objects.none()
            return base_queryset.filter(schedule__bus__agency=agency)

        if user.is_superuser:
            return base_queryset

        return base_queryset.filter(user=user)

    @action(detail=False, methods=["get"])
    def my_bookings(self, request):
        """Get user's bookings"""
        bookings = self.get_queryset()
        serializer = self.get_serializer(bookings, many=True)
        return Response(serializer.data)


class PricingViewSet(viewsets.ViewSet):
    """Pricing viewset"""

    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    @action(detail=False, methods=["post"])
    def calculate_multiple(self, request):
        """Calculate prices for multiple schedules"""
        schedule_ids = request.data.get("schedule_ids", [])

        if not schedule_ids:
            return Response(
                {"error": "Schedule IDs required"}, status=status.HTTP_400_BAD_REQUEST
            )

        try:
            pricing_service = DynamicPricingService()
            prices = pricing_service.get_multiple_prices(schedule_ids, request.user)

            return Response({"prices": prices})
        except Exception as e:
            logger.error(f"Error calculating multiple prices: {str(e)}")
            return Response(
                {"error": "Internal server error"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class SearchViewSet(viewsets.ViewSet):
    """Search viewset"""

    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    @action(detail=False, methods=["get"])
    def featured(self, request):
        """Return upcoming real schedules for landing-page discovery widgets."""
        try:
            requested_limit = int(request.query_params.get("limit", 6))
        except (TypeError, ValueError):
            requested_limit = 6

        limit = max(1, min(requested_limit, 12))
        now = timezone.now()
        pricing_user = _get_pricing_user(request)
        _sync_buses_for_searchability(
            Bus.objects.filter(
                is_active=True,
                route__is_active=True,
            )
        )

        schedules = (
            BusSchedule.objects.filter(
                is_active=True,
                bus__is_active=True,
                bus__route__is_active=True,
                departure_time__gte=now,
            )
            .select_related("bus", "bus__agency", "bus__route")
            .order_by("departure_time", "bus__route__source", "bus__route__destination")
        )

        featured_buses = []
        seen_bus_routes = set()
        for schedule in schedules:
            _ensure_bus_seat_inventory(schedule.bus)
            route = schedule.bus.route
            unique_key = (str(schedule.bus_id), route.source.lower(), route.destination.lower())
            if unique_key in seen_bus_routes:
                continue

            bus_data = BusScheduleSerializer(schedule).data
            price_info = _build_pricing_preview(schedule, pricing_user)
            amenities = list(schedule.bus.amenities or [])
            highlights = amenities[:3]
            if not highlights:
                highlights = [
                    str(schedule.bus.get_bus_type_display()),
                    f"Comfort level {schedule.bus.comfort_level}",
                ]

            bus_data["pricing_preview"] = price_info
            bus_data["current_price"] = price_info.get(
                "final_price", bus_data.get("base_price")
            )
            bus_data["demand_level"] = price_info.get("demand_level")
            bus_data["stops_count"] = _get_route_stop_queryset(
                schedule.bus.route,
                schedule.bus,
            ).count()
            bus_data["feature_highlights"] = highlights
            bus_data["travel_date"] = schedule.departure_time.date().isoformat()
            bus_data["favorite_bus"] = _get_favorite_bus_payload(
                request.user,
                schedule.bus,
            )
            featured_buses.append(bus_data)
            seen_bus_routes.add(unique_key)

            if len(featured_buses) >= limit:
                break

        live_demand = []
        for item in sorted(
            featured_buses,
            key=lambda bus: float(bus.get("occupancy_rate") or 0),
            reverse=True,
        )[:3]:
            route = item.get("bus", {}).get("route", {})
            live_demand.append(
                {
                    "schedule_id": item.get("id"),
                    "route_name": f"{route.get('source', '')} to {route.get('destination', '')}".strip(),
                    "occupancy_rate": float(item.get("occupancy_rate") or 0),
                    "demand_level": item.get("demand_level") or "unknown",
                    "current_price": item.get("current_price"),
                    "travel_date": item.get("travel_date"),
                }
            )

        best_deal = None
        if featured_buses:
            best_bus = min(
                featured_buses,
                key=lambda bus: float(bus.get("current_price") or bus.get("base_price") or 0),
            )
            route = best_bus.get("bus", {}).get("route", {})
            best_deal = {
                "schedule_id": best_bus.get("id"),
                "route_name": f"{route.get('source', '')} to {route.get('destination', '')}".strip(),
                "current_price": best_bus.get("current_price"),
                "travel_date": best_bus.get("travel_date"),
            }

        return Response(
            {
                "featured_buses": featured_buses,
                "live_demand": live_demand,
                "best_deal": best_deal,
            }
        )

    @action(detail=False, methods=["get"])
    def routes(self, request):
        """Get all available routes"""
        routes = Route.objects.filter(is_active=True)
        data = [
            {"source": route.source, "destination": route.destination}
            for route in routes
        ]
        return Response({"routes": data})

    @action(detail=False, methods=["get"])
    def agencies(self, request):
        """Get all bus agencies"""
        agencies = BusAgency.objects.filter(is_active=True)
        data = [
            {"id": str(agency.id), "name": agency.name, "rating": float(agency.rating)}
            for agency in agencies
        ]
        return Response({"agencies": data})


MEMBERSHIP_PLAN_DEFINITIONS = {
    "regular": {
        "title": "Regular",
        "description": "Free account with standard pricing and fundamental search features.",
        "monthly_price": 0,
        "discount": 0,
        "loyalty_multiplier": 1,
        "hero_note": "Base plan with straightforward booking and search experiences.",
        "benefits": [
            "Standard Pricing",
            "Search & Book",
            "Flexible Cancellation: 80% refund on all cancellations",
        ],
        "action_label": "Stay on Regular",
        "active_label": "Current Plan",
        "cancellation_refund": {"percent": 80, "window_hours": 0},
    },
    "silver": {
        "title": "Silver",
        "description": "For frequent travelers who want priority support and a small fare discount.",
        "monthly_price": 149,
        "discount": 5,
        "loyalty_multiplier": 1,
        "hero_note": "Enjoy 5% off fares, priority support, and AI fare-drop alerts.",
        "benefits": [
            "5% Flat Discount",
            "Priority Support",
            "AI Fare Drop Alerts",
            "Premium Cancellation: 90% refund on all cancellations",
        ],
        "action_label": "Upgrade to Silver",
        "active_label": "Silver Member",
        "cancellation_refund": {"percent": 90, "window_hours": 0},
    },
    "gold": {
        "title": "Gold",
        "description": "Pro traveler package with deeper discounts and no cancellation fees.",
        "monthly_price": 299,
        "discount": 15,
        "loyalty_multiplier": 2,
        "hero_note": "15% discounts, free cancellations, and double loyalty points.",
        "benefits": [
            "15% Flat Discount",
            "Free Cancellation",
            "2x Loyalty Points",
        ],
        "action_label": "Get Gold",
        "active_label": "Gold Member",
        "cancellation_refund": {"percent": 100, "window_hours": 0},
    },
    "platinum": {
        "title": "Platinum",
        "description": "Premium membership with maximum discounts, alerts, and flexible trip protection.",
        "monthly_price": 499,
        "discount": 15,
        "loyalty_multiplier": 2,
        "hero_note": "Premium fare protection, instant alerts, and VIP trip support.",
        "benefits": [
            "15% Flat Discount",
            "Free Cancellation",
            "Priority Location Alerts",
            "2x Loyalty Points",
        ],
        "action_label": "Go Platinum",
        "active_label": "Platinum Member",
        "cancellation_refund": {"percent": 100, "window_hours": 0},
    },
}
MEMBERSHIP_PLAN_ORDER = ["regular", "silver", "gold", "platinum"]

class UserStatsView(APIView):
    """User statistics endpoint"""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        today = timezone.now()

        # Aggregate user stats
        bookings = Booking.objects.filter(user=user, booking_status="confirmed")
        upcoming_bookings = bookings.filter(schedule__departure_time__gte=today)

        saved_routes_count = SavedRoute.objects.filter(user=user).count()
        favorite_buses_count = FavoriteBus.objects.filter(user=user).count()
        top_favorite_bus = (
            FavoriteBus.objects.filter(user=user)
            .select_related("bus", "bus__route", "bus__agency")
            .first()
        )

        # Most frequent route for demand forecast
        frequent_route = Route.objects.filter(
            buses__schedules__bookings__user=user,
            buses__schedules__bookings__booking_status="confirmed"
        ).annotate(booking_count=Count('buses__schedules__bookings')).order_by('-booking_count').first()

        demand_forecast = []
        for offset in range(1, 8):
            day = (today + timedelta(days=offset)).date()
            if frequent_route:
                forecast = ml_loader.predict_demand(
                    source=frequent_route.source,
                    destination=frequent_route.destination,
                    travel_date=day,
                )
                day_count = round(float(forecast.get("predicted_demand", 0)))
            else:
                day_count = 0
            demand_forecast.append(day_count)

        stats = {
            "total_bookings": bookings.count(),
            "upcoming_trips": upcoming_bookings.count(),
            "loyalty_points": user.loyalty_points,
            "saved_routes": saved_routes_count,
            "favorite_buses": favorite_buses_count,
            "membership_type": user.membership_type.title(),
            "demand_forecast": demand_forecast,
            "frequent_route": frequent_route.source + " to " + frequent_route.destination if frequent_route else "No recent routes",
            "top_favorite_bus": (
                {
                    "bus_id": str(top_favorite_bus.bus_id),
                    "bus_number": top_favorite_bus.bus.bus_number,
                    "agency_name": top_favorite_bus.bus.agency.name if top_favorite_bus.bus.agency_id else "",
                    "source": top_favorite_bus.bus.route.source if top_favorite_bus.bus.route_id else "",
                    "destination": top_favorite_bus.bus.route.destination if top_favorite_bus.bus.route_id else "",
                    "view_count": top_favorite_bus.view_count,
                    "last_viewed_at": top_favorite_bus.last_viewed_at.isoformat() if top_favorite_bus.last_viewed_at else None,
                }
                if top_favorite_bus
                else None
            ),
        }

        return Response(stats)


class MembershipView(APIView):
    """Membership upgrade and status endpoint"""

    permission_classes = [permissions.IsAuthenticated]

    def _plan_payload(self, plan_id):
        plan = MEMBERSHIP_PLAN_DEFINITIONS.get(plan_id, {})
        monthly_price = Decimal(str(plan.get("monthly_price", 0)))
        return {
            "id": plan_id,
            "title": plan.get("title", plan_id.title()),
            "description": plan.get("description", ""),
            "monthly_price": float(monthly_price),
            "discount": plan.get("discount", 0),
            "hero_note": plan.get("hero_note"),
            "benefits": plan.get("benefits", []),
            "action_label": plan.get("action_label"),
            "active_label": plan.get("active_label"),
            "cancellation_refund": plan.get("cancellation_refund"),
            "payment_required": monthly_price > 0,
        }

    def _serialize_plans(self):
        return [self._plan_payload(plan_id) for plan_id in MEMBERSHIP_PLAN_ORDER]

    def _response_payload(self, user):
        membership = _sync_membership_record(user, user.membership_type)
        plans = self._serialize_plans()
        current_plan = self._plan_payload(user.membership_type)
        return {
            "membership_type": user.membership_type,
            "membership_label": current_plan.get("title", user.membership_type.title()),
            "current_plan": current_plan,
            "plans": plans,
            "loyalty_points": user.loyalty_points,
            "membership_status": membership.status,
            "membership_started_at": membership.started_at,
        }

    def get(self, request):
        return Response(self._response_payload(request.user))

    def post(self, request):
        plan_id = (request.data.get("plan") or "").lower()
        if plan_id not in MEMBERSHIP_PLAN_DEFINITIONS:
            return Response({"error": "Invalid membership plan"}, status=status.HTTP_400_BAD_REQUEST)
        if plan_id == request.user.membership_type:
            return Response({"error": "You are already on this plan"}, status=status.HTTP_400_BAD_REQUEST)
        plan_definition = MEMBERSHIP_PLAN_DEFINITIONS[plan_id]
        plan_price = Decimal(str(plan_definition.get("monthly_price", 0)))
        payment_method = str(request.data.get("payment_method") or "").strip().lower()
        gateway_response = request.data.get("gateway_response") or {}

        valid_payment_methods = {choice[0] for choice in Payment.PAYMENT_METHODS}
        if plan_price > 0 and payment_method not in valid_payment_methods:
            return Response(
                {"error": "Payment method is required to activate this membership."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            request.user.membership_type = plan_id
            request.user.save(update_fields=["membership_type"])
            membership = _sync_membership_record(request.user, plan_id)
            membership_payment = None

            if plan_price > 0:
                membership_payment = MembershipPayment.objects.create(
                    user=request.user,
                    membership=membership,
                    plan_type=plan_id,
                    payment_method=payment_method,
                    transaction_id=f"MEM{uuid.uuid4().hex[:12].upper()}",
                    amount=plan_price,
                    is_successful=True,
                    gateway_response=gateway_response if isinstance(gateway_response, dict) else {},
                )

            _create_notification_once(
                request.user,
                "membership_update",
                "Membership Updated",
                (
                    f"Your membership has been updated to "
                    f"{plan_definition['title']}."
                ),
                dedupe_hours=1,
            )

        payload = self._response_payload(request.user)
        if membership_payment:
            payload["payment"] = MembershipPaymentSerializer(membership_payment).data
            payload["message"] = (
                f"Payment received. {plan_definition['title']} membership is now active."
            )
        else:
            payload["message"] = f"{plan_definition['title']} membership activated."
        return Response(payload)


class AdminViewSet(viewsets.ViewSet):
    """Admin viewset"""

    permission_classes = [permissions.IsAuthenticated]

    @action(detail=False, methods=["get"])
    def stats(self, request):
        """Get admin statistics"""
        if not _is_admin_user(request.user):
            return Response(
                {"error": "Admin access required"}, status=status.HTTP_403_FORBIDDEN
            )

        try:
            ml_loader.load_models()
            # Calculate statistics
            today = timezone.now().date()
            last_30_days = today - timedelta(days=30)

            # Revenue and bookings
            bookings = Booking.objects.filter(
                booking_status="confirmed", booking_time__date__gte=last_30_days
            )

            total_revenue = bookings.aggregate(total=Sum("final_price"))["total"] or 0
            total_bookings = bookings.count()
            avg_occupancy = (
                BusSchedule.objects.filter(
                    departure_time__date__gte=last_30_days
                ).aggregate(avg=Avg("bus__total_seats"))["avg"]
                or 0
            )

            # Fraud alerts
            fraud_alerts = FraudAlert.objects.filter(
                created_at__date__gte=last_30_days
            ).count()

            # Active users
            active_users = User.objects.filter(
                last_login__date__gte=last_30_days
            ).count()

            # Peak routes
            peak_routes = (
                bookings.values(
                    "schedule__bus__route__source", "schedule__bus__route__destination"
                )
                .annotate(count=Count("id"))
                .order_by("-count")[:5]
            )

            stats = {
                "total_revenue": float(total_revenue),
                "total_bookings": total_bookings,
                "avg_occupancy": float(avg_occupancy),
                "ml_accuracy": max(
                    0.0,
                    float(
                        (
                            ml_loader.price_metadata.get("performance_metrics", {}).get("r2")
                            or 0.0
                        )
                    )
                    * 100.0,
                ),
                "fraud_alerts": fraud_alerts,
                "active_users": active_users,
                "peak_routes": list(peak_routes),
                "demand_analytics": {}, # Added missing field
            }

            serializer = AdminStatsSerializer(data=stats)
            if serializer.is_valid():
                return Response(serializer.data)
            else:
                return Response(stats)

        except Exception as e:
            logger.error(f"Error getting admin stats: {str(e)}")
            return Response(
                {"error": "Internal server error"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=["get"])
    def demand_analytics(self, request):
        """Get demand analytics"""
        if not _is_admin_user(request.user):
            return Response(
                {"error": "Admin access required"}, status=status.HTTP_403_FORBIDDEN
            )

        try:
            # Route-wise demand
            route_demand = (
                Booking.objects.filter(booking_status="confirmed")
                .values(
                    "schedule__bus__route__source", "schedule__bus__route__destination"
                )
                .annotate(demand=Count("id"), revenue=Sum("final_price"))
                .order_by("-demand")
            )

            top_routes = list(route_demand[:5])
            forecast_start = timezone.now().date()
            route_forecasts = []
            demand_trends = {}
            occupancy_heatmap = []

            for route in top_routes:
                source = route["schedule__bus__route__source"]
                destination = route["schedule__bus__route__destination"]
                route_name = f"{source} to {destination}"
                predictions = []

                for offset in range(1, 8):
                    target_date = forecast_start + timedelta(days=offset)
                    forecast = ml_loader.predict_demand(
                        source=source,
                        destination=destination,
                        travel_date=target_date,
                    )
                    predictions.append(
                        {
                            "date": target_date.isoformat(),
                            "predicted_demand": round(
                                float(forecast.get("predicted_demand", 0.0)), 2
                            ),
                            "demand_level": forecast.get("demand_level", "Medium"),
                        }
                    )

                demand_trends[route_name] = predictions
                average_forecast = (
                    sum(item["predicted_demand"] for item in predictions) / len(predictions)
                    if predictions
                    else 0.0
                )
                peak_day = max(
                    predictions,
                    key=lambda item: item["predicted_demand"],
                    default={"date": None},
                )
                route_forecasts.append(
                    {
                        "route": route_name,
                        "next_7_day_avg_demand": round(average_forecast, 2),
                        "peak_forecast_day": peak_day["date"],
                    }
                )

                schedules = BusSchedule.objects.filter(
                    bus__route__source=source,
                    bus__route__destination=destination,
                ).select_related("bus")
                occupancy_values = []
                for schedule in schedules:
                    if schedule.bus.total_seats:
                        occupancy_values.append(
                            (
                                (schedule.bus.total_seats - schedule.available_seats)
                                / schedule.bus.total_seats
                            )
                            * 100
                        )
                occupancy_heatmap.append(
                    {
                        "route": route_name,
                        "avg_occupancy": round(
                            sum(occupancy_values) / len(occupancy_values), 2
                        )
                        if occupancy_values
                        else 0.0,
                    }
                )

            seasonal_forecast = {
                "generated_on": forecast_start.isoformat(),
                "model": ml_loader.demand_metadata.get("model_name", "historical_profile"),
                "top_route_forecasts": route_forecasts,
            }

            analytics = {
                "route_demand": list(route_demand),
                "seasonal_forecast": seasonal_forecast,
                "occupancy_heatmap": occupancy_heatmap,
                "demand_trends": demand_trends,
            }

            serializer = DemandAnalyticsSerializer(data=analytics)
            if serializer.is_valid():
                return Response(serializer.data)
            else:
                return Response(analytics)

        except Exception as e:
            logger.error(f"Error getting demand analytics: {str(e)}")
            return Response(
                {"error": "Internal server error"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=["post"])
    def update_pricing_rule(self, request):
        """Update pricing rules"""
        if not _is_admin_user(request.user):
            return Response(
                {"error": "Admin access required"}, status=status.HTTP_403_FORBIDDEN
            )

        try:
            pricing_service = DynamicPricingService()
            rules_data = request.data.get("rules", [])

            success = pricing_service.update_pricing_rules(rules_data)

            if success:
                return Response({"message": "Pricing rules updated successfully"})
            else:
                return Response(
                    {"error": "Failed to update pricing rules"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        except Exception as e:
            logger.error(f"Error updating pricing rules: {str(e)}")
            return Response(
                {"error": "Internal server error"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class AdminUserManagementView(APIView):
    """Admin endpoint to list and update platform users."""

    permission_classes = [permissions.IsAuthenticated]

    def _base_queryset(self):
        return User.objects.select_related("membership").annotate(
            bookings_count=Count("bookings", distinct=True),
            fraud_alert_count=Count("fraud_alerts", distinct=True),
        ).order_by("-date_joined")

    def get(self, request):
        if not _is_admin_user(request.user):
            return Response(
                {"error": "Admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )

        users = self._base_queryset()
        role = request.GET.get("role")
        search_term = (request.GET.get("q") or "").strip()
        is_active = request.GET.get("is_active")

        if role:
            users = users.filter(role=role)
        if is_active in {"true", "false"}:
            users = users.filter(is_active=is_active == "true")
        if search_term:
            users = users.filter(
                Q(email__icontains=search_term)
                | Q(username__icontains=search_term)
                | Q(first_name__icontains=search_term)
                | Q(last_name__icontains=search_term)
            )

        serializer = AdminUserManagementSerializer(users, many=True)
        return Response({"count": users.count(), "users": serializer.data})

    def patch(self, request, user_id):
        if not _is_admin_user(request.user):
            return Response(
                {"error": "Admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response(
                {"error": "User not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = AdminUserUpdateSerializer(user, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        updated_user = serializer.save()
        updated_user.is_staff = updated_user.role == "admin" or updated_user.is_superuser
        updated_user.save(update_fields=["is_staff"])
        _sync_membership_record(updated_user, updated_user.membership_type)

        refreshed_user = self._base_queryset().get(id=updated_user.id)
        return Response(
            {
                "message": "User updated successfully",
                "user": AdminUserManagementSerializer(refreshed_user).data,
            }
        )


class AdminFraudAlertsView(APIView):
    """Admin endpoint to list fraud alerts."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if not _is_admin_user(request.user):
            return Response(
                {"error": "Admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )

        alerts = FraudAlert.objects.select_related(
            "user",
            "booking",
            "resolved_by",
        ).order_by("-created_at")

        severity = request.GET.get("severity")
        resolved = request.GET.get("resolved")
        lookback_days = int(request.GET.get("days", 30))

        if severity:
            alerts = alerts.filter(severity=severity)
        if resolved in {"true", "false"}:
            alerts = alerts.filter(is_resolved=resolved == "true")
        if lookback_days > 0:
            alerts = alerts.filter(
                created_at__gte=timezone.now() - timedelta(days=lookback_days)
            )

        fraud_service = FraudDetectionService()
        summary = fraud_service.get_fraud_statistics(days=lookback_days)

        return Response(
            {
                "count": alerts.count(),
                "summary": summary,
                "alerts": FraudAlertSerializer(alerts, many=True).data,
            }
        )


class AdminFraudAlertResolveView(APIView):
    """Admin endpoint to resolve a fraud alert."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, alert_id):
        if not _is_admin_user(request.user):
            return Response(
                {"error": "Admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )

        resolution_notes = (
            request.data.get("resolution_notes")
            or request.data.get("notes")
            or "Resolved by admin"
        ).strip()

        fraud_service = FraudDetectionService()
        if not fraud_service.resolve_fraud_alert(alert_id, request.user, resolution_notes):
            return Response(
                {"error": "Fraud alert not found or could not be resolved"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        alert = FraudAlert.objects.select_related("user", "booking", "resolved_by").get(
            id=alert_id
        )
        return Response(
            {
                "message": "Fraud alert resolved successfully",
                "alert": FraudAlertSerializer(alert).data,
            }
        )

    patch = post


class AdminNotificationsView(APIView):
    """Admin broadcast and monitoring endpoint for system notifications."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if not _is_admin_user(request.user):
            return Response(
                {"error": "Admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )

        notifications = Notification.objects.select_related("user").order_by("-created_at")
        notification_type = (request.GET.get("notification_type") or "").strip()
        audience = (request.GET.get("audience") or "").strip().lower()

        if notification_type:
            notifications = notifications.filter(notification_type=notification_type)

        if audience == "passengers":
            notifications = notifications.filter(user__role="user")
        elif audience == "operators":
            notifications = notifications.filter(user__role="bus_owner")
        elif audience == "admins":
            notifications = notifications.filter(
                Q(user__role="admin") | Q(user__is_superuser=True)
            )

        serializer = NotificationSerializer(notifications[:100], many=True)
        return Response(
            {
                "count": notifications.count(),
                "notifications": serializer.data,
            }
        )

    def post(self, request):
        if not _is_admin_user(request.user):
            return Response(
                {"error": "Admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )

        title = str(request.data.get("title") or "").strip()
        message = str(request.data.get("message") or "").strip()
        notification_type = str(
            request.data.get("notification_type") or "system_update"
        ).strip()
        audience = str(request.data.get("audience") or "all").strip().lower()
        user_ids = request.data.get("user_ids") or []

        valid_types = {choice[0] for choice in Notification.NOTIFICATION_TYPES}
        if notification_type not in valid_types:
            return Response(
                {"error": "Invalid notification type"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not title or not message:
            return Response(
                {"error": "Title and message are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        users = User.objects.filter(is_active=True)
        if audience == "passengers":
            users = users.filter(role="user")
        elif audience == "operators":
            users = users.filter(role="bus_owner")
        elif audience == "admins":
            users = users.filter(Q(role="admin") | Q(is_superuser=True))
        elif audience == "selected" and user_ids:
            users = users.filter(id__in=user_ids)

        created_notifications = [
            Notification(
                user=user,
                notification_type=notification_type,
                title=title,
                message=message,
            )
            for user in users
        ]
        Notification.objects.bulk_create(created_notifications)

        return Response(
            {
                "message": "Notification broadcast sent successfully",
                "recipients": len(created_notifications),
            },
            status=status.HTTP_201_CREATED,
        )


class AdminReportsView(APIView):
    """Admin report generation endpoint."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if not _is_admin_user(request.user):
            return Response(
                {"error": "Admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )

        period = request.GET.get("period", "monthly")
        export_format = request.GET.get("format", "json").lower()

        try:
            payload = _build_admin_report_payload(period)
            
            if export_format == "csv":
                return self._export_csv(payload)
            elif export_format == "pdf":
                return self._export_pdf(payload)
            
            # Default to JSON
            return Response(payload)
        except Exception as exc:
            logger.error("Error generating admin report: %s", exc)
            return Response(
                {
                    "error": "Unable to generate admin report",
                    "detail": str(exc),
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def _export_csv(self, payload):
        """Export report data to CSV"""
        response = HttpResponse(content_type="text/csv")
        period_label = payload.get("period_label", "Report")
        filename = f"smartbus-{period_label.lower()}-report-{timezone.now().strftime('%Y%m%d')}.csv"
        response["Content-Disposition"] = f'attachment; filename="{filename}"'

        writer = csv.writer(response)
        
        # Header Section
        writer.writerow(["=" * 50])
        writer.writerow(["SMARTBUS AI PLATFORM ANALYTICS REPORT"])
        writer.writerow(["=" * 50])
        writer.writerow(["Report Period:", period_label])
        writer.writerow(["Date Range:", payload.get("range", {}).get("label")])
        writer.writerow(["Generated At:", payload.get("generated_at")])
        writer.writerow([])
        
        # Executive Summary
        summary = payload.get("summary", {})
        writer.writerow(["--- EXECUTIVE SUMMARY ---"])
        writer.writerow(["Metric", "Value"])
        writer.writerow(["Total Revenue (INR)", f"{summary.get('revenue_total', 0):.2f}"])
        writer.writerow(["Confirmed Bookings", summary.get('confirmed_bookings', 0)])
        writer.writerow(["Avg Occupancy Rate", f"{summary.get('avg_occupancy', 0):.1f}%"])
        writer.writerow(["AI Yield Uplift", f"{summary.get('pricing_delta_pct', 0):.1f}%"])
        writer.writerow([])
        
        # Route Performance
        writer.writerow(["--- ROUTE PERFORMANCE METRICS ---"])
        writer.writerow(["Route", "Total Bookings", "Confirmed", "Cancelled", "Net Revenue (INR)", "Base Fare Revenue", "AI Price Delta", "Avg Fare", "Occupancy (%)"])
        for route in payload.get("route_details", []):
            writer.writerow([
                route.get("route"),
                route.get("bookings"),
                route.get("confirmed_bookings"),
                route.get("cancelled_bookings"),
                f"{route.get('revenue', 0):.2f}",
                f"{route.get('base_revenue', 0):.2f}",
                f"{route.get('ai_delta', 0):.2f}",
                f"{route.get('avg_fare', 0):.2f}",
                f"{route.get('occupancy_rate', 0):.1f}%"
            ])
        writer.writerow([])

        # Financial Summary by Operator
        writer.writerow(["--- FINANCIALS BY OPERATOR ---"])
        writer.writerow(["Operator / Agency", "Confirmed Bookings", "Generated Revenue (INR)"])
        for op in payload.get("operators", []):
            writer.writerow([
                op.get("name"),
                op.get("bookings"),
                f"{op.get('revenue', 0):.2f}"
            ])
        writer.writerow([])

        # AI & ML Insights
        ai = payload.get("ai_insights", {})
        fraud = ai.get("fraud_detection_log", {})
        pricing = ai.get("pricing_adjustments", {})
        forecast = ai.get("demand_forecast_accuracy", {})
        
        writer.writerow(["--- AI & SYSTEM HEALTH INSIGHTS ---"])
        writer.writerow(["Category", "Metric", "Value"])
        writer.writerow(["Forecasting", "Average Accuracy", f"{forecast.get('average_accuracy', 0):.1f}%"])
        writer.writerow(["Dynamic Pricing", "Surge Interventions", f"{pricing.get('surge_percentage', 0):.1f}%"])
        writer.writerow(["Fraud Detection", "Total Alerts", fraud.get('total_alerts', 0)])
        writer.writerow(["Fraud Detection", "Resolved Alerts", fraud.get('resolved_alerts', 0)])
        writer.writerow([])
        writer.writerow(["END OF REPORT"])
        
        return response

    def _export_pdf(self, payload):
        """Export report data to PDF using xhtml2pdf"""
        from xhtml2pdf import pisa
        template_path = "admin/report_pdf.html"
        context = {
            "report": payload,
            "summary": payload.get("summary", {}),
            "executive": payload.get("executive_summary", {}),
            "financials": payload.get("financials", {}),
            "ai": payload.get("ai_insights", {}),
            "operational": payload.get("operational_metrics", {}),
            "timestamp": timezone.now(),
        }
        
        # HTML to PDF
        html = render_to_string(template_path, context)
        result = io.BytesIO()
        pdf = pisa.pisaDocument(io.BytesIO(html.encode("UTF-8")), result)
        
        if not pdf.err:
            period_label = payload.get("period_label", "Report")
            filename = f"smartbus-{period_label.lower()}-report-{timezone.now().strftime('%Y%m%d')}.pdf"
            response = HttpResponse(result.getvalue(), content_type="application/pdf")
            response["Content-Disposition"] = f'attachment; filename="{filename}"'
            return response
        
        return Response({"error": "PDF generation failed"}, status=500)


# Error handlers
@require_http_methods(["GET", "POST", "PUT", "DELETE"])
def handler404(request, exception):
    """Custom 404 handler"""
    return JsonResponse(
        {
            "error": "Endpoint not found",
            "status_code": 404,
            "message": "The requested API endpoint does not exist",
        },
        status=404,
    )


@require_http_methods(["GET", "POST", "PUT", "DELETE"])
def handler500(request):
    """Custom 500 handler"""
    return JsonResponse(
        {
            "error": "Internal server error",
            "status_code": 500,
            "message": "An unexpected error occurred on the server",
        },
        status=500,
    )


# Route Management ViewSet
class RouteViewSet(viewsets.ModelViewSet):
    """ViewSet for managing routes (Professional Version)"""
    serializer_class = RouteSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'id'

    def _can_manage_routes(self):
        return _is_operator_user(self.request.user) or _is_admin_user(self.request.user)

    def get_queryset(self):
        """Show only global routes and routes owned by the user's agency"""
        agency = _get_agency_for_user(self.request.user)
        if _is_admin_user(self.request.user):
            return Route.objects.filter(is_active=True).order_by("source", "destination")
        return Route.objects.filter(
            Q(agency=agency) | Q(agency__isnull=True),
            is_active=True,
        ).order_by("source", "destination")

    def list(self, request, *args, **kwargs):
        """Add the 'can_manage' flag to the response data"""
        response = super().list(request, *args, **kwargs)
        agency = BusAgency.objects.filter(owner=request.user).first()
        agency_id = str(agency.id) if agency else None
        
        # Handle paginated (dict with 'results') or non-paginated (list) responses
        data_list = response.data.get('results', response.data) if isinstance(response.data, dict) else response.data
        
        for route_data in data_list:
            if isinstance(route_data, dict):
                route_data['can_manage'] = route_data.get('agency') == agency_id and agency_id is not None
        return response

    def perform_create(self, serializer):
        """Automatically assign the route to the user's agency"""
        agency = _ensure_bus_agency_for_user(self.request.user, self.request.data)
        if _is_admin_user(self.request.user) and self.request.data.get("agency_id"):
            agency = BusAgency.objects.filter(id=self.request.data.get("agency_id")).first()
        serializer.save(agency=agency)

    def perform_update(self, serializer):
        route = serializer.save()
        for bus in Bus.objects.filter(route=route, is_active=True).select_related("route"):
            _sync_bus_search_schedules(bus)

    def create(self, request, *args, **kwargs):
        if not self._can_manage_routes():
            return Response(
                {"error": "Bus operator or admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )
        if _is_operator_user(request.user):
            _ensure_bus_agency_for_user(request.user, request.data)
        return super().create(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        """Ensure users can only edit their own agency routes"""
        route = self.get_object()
        agency = _get_agency_for_user(request.user)

        if not self._can_manage_routes():
            return Response(
                {"error": "Bus operator or admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )
        if not _is_admin_user(request.user) and (
            not route.agency or route.agency != agency
        ):
            return Response({"error": "You do not have permission to edit this route"}, status=403)
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        """Ensure users can only delete their own agency routes"""
        route = self.get_object()
        agency = _get_agency_for_user(request.user)

        if not self._can_manage_routes():
            return Response(
                {"error": "Bus operator or admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )
        if not _is_admin_user(request.user) and (
            not route.agency or route.agency != agency
        ):
            return Response({"error": "You can only delete routes created by your agency"}, status=403)
        return super().destroy(request, *args, **kwargs)





# Bus Management Views
@method_decorator(csrf_exempt, name='dispatch')
class BusManagementView(APIView):
    """Bus management view for bus owners"""

    permission_classes = [permissions.IsAuthenticated]

    def _get_agency(self, request):
        if _is_admin_user(request.user):
            agency_id = request.GET.get("agency_id") or request.data.get("agency_id")
            if agency_id:
                return BusAgency.objects.filter(id=agency_id).first()
            return None
        return _ensure_bus_agency_for_user(request.user, request.data)

    def get(self, request):
        """Get buses managed by the current operator or admin."""
        if not (_is_operator_user(request.user) or _is_admin_user(request.user)):
            return Response(
                {"error": "Bus operator or admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )

        agency = self._get_agency(request)
        try:
            buses = Bus.objects.select_related("agency", "route")
            if agency:
                buses = buses.filter(agency=agency)
            elif not _is_admin_user(request.user):
                return Response({"error": "No bus agency found for this user"}, status=404)
            serializer = BusSerializer(buses, many=True)
            return Response(serializer.data)
        except Exception as e:
            logger.error(f"Error fetching buses: {str(e)}")
            return Response({"error": str(e)}, status=500)

    def post(self, request):
        """Create a new bus"""
        if not (_is_operator_user(request.user) or _is_admin_user(request.user)):
            return Response(
                {"error": "Bus operator or admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            agency = self._get_agency(request)
            if not agency:
                return Response(
                    {"error": "No bus agency found for this request"},
                    status=status.HTTP_404_NOT_FOUND,
                )

            route_id = request.data.get("route_id")
            if not route_id:
                return Response({"error": "Route ID is required"}, status=400)

            try:
                route = Route.objects.get(id=route_id, is_active=True)
            except Route.DoesNotExist:
                return Response({"error": "Invalid route ID"}, status=400)

            if route.agency and route.agency != agency and not _is_admin_user(request.user):
                return Response(
                    {"error": "You can only create buses for your own or shared routes"},
                    status=status.HTTP_403_FORBIDDEN,
                )

            amenities = request.data.get("amenities", [])
            if isinstance(amenities, str):
                amenities = [item.strip() for item in amenities.split(",") if item.strip()]

            per_person_charge = request.data.get("perPersonCharge")
            if per_person_charge in (None, ""):
                per_person_charge = request.data.get("per_person_charge")
            if per_person_charge in (None, ""):
                per_person_charge = route.base_fare

            bus = Bus.objects.create(
                agency=agency,
                route=route,
                bus_number=request.data.get("busNumber") or request.data.get("bus_number"),
                bus_type=request.data.get("busType") or request.data.get("bus_type"),
                total_seats=request.data.get("totalSeats") or request.data.get("total_seats"),
                per_person_charge=per_person_charge,
                comfort_level=request.data.get("comfortLevel")
                or request.data.get("comfort_level")
                or 1,
                amenities=amenities,
            )
            _auto_generate_seats(bus)
            _sync_bus_search_schedules(bus)
            return Response(BusSerializer(bus).data, status=201)
        except Exception as e:
            logger.error(f"Error creating bus: {str(e)}")
            return Response({"error": str(e)}, status=500)

@method_decorator(csrf_exempt, name='dispatch')
class BusDetailView(APIView):
    """Bus detail view for individual bus operations (Edit/Delete)"""

    permission_classes = [permissions.IsAuthenticated]

    def _get_bus(self, request, bus_id):
        return _get_bus_from_identifier(bus_id, _resolve_bus_queryset_for_user(request.user))

    def get(self, request, bus_id):
        """Get bus details"""
        if not (_is_operator_user(request.user) or _is_admin_user(request.user)):
            return Response(
                {"error": "Bus operator or admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            bus = self._get_bus(request, bus_id)
            serializer = BusSerializer(bus)
            seat_count = Seat.objects.filter(bus=bus, is_active=True).count()
            stop_count = _get_route_stop_queryset(bus.route, bus).count()
            return Response(
                {
                    **serializer.data,
                    "configured_seats": seat_count,
                    "stops_count": stop_count,
                }
            )
        except Bus.DoesNotExist:
            return Response({"error": "Bus not found"}, status=404)
    
    def put(self, request, bus_id):
        """Update bus details"""
        if not (_is_operator_user(request.user) or _is_admin_user(request.user)):
            return Response(
                {"error": "Bus operator or admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            bus = self._get_bus(request, bus_id)
            if request.data.get("busNumber") or request.data.get("bus_number"):
                bus.bus_number = request.data.get("busNumber") or request.data.get("bus_number")
            if request.data.get("busType") or request.data.get("bus_type"):
                bus.bus_type = request.data.get("busType") or request.data.get("bus_type")
            if request.data.get("totalSeats") or request.data.get("total_seats"):
                bus.total_seats = request.data.get("totalSeats") or request.data.get("total_seats")
            if request.data.get("perPersonCharge") is not None or request.data.get("per_person_charge") is not None:
                per_person_charge = request.data.get("perPersonCharge")
                if per_person_charge in (None, ""):
                    per_person_charge = request.data.get("per_person_charge")
                bus.per_person_charge = per_person_charge or None
            if request.data.get("comfortLevel") or request.data.get("comfort_level"):
                bus.comfort_level = request.data.get("comfortLevel") or request.data.get("comfort_level")
            if request.data.get("amenities") is not None:
                amenities = request.data.get("amenities")
                if isinstance(amenities, str):
                    amenities = [item.strip() for item in amenities.split(",") if item.strip()]
                bus.amenities = amenities
            if request.data.get("route_id"):
                bus.route = Route.objects.get(id=request.data.get("route_id"), is_active=True)
            bus.save()
            # Auto-generate seats for buses that were created before this feature
            if not Seat.objects.filter(bus=bus, is_active=True).exists():
                _auto_generate_seats(bus)
            _sync_bus_search_schedules(bus)
            serializer = BusSerializer(bus)
            return Response(serializer.data)
        except Bus.DoesNotExist:
            return Response({"error": "Bus not found"}, status=404)
        except Route.DoesNotExist:
            return Response({"error": "Invalid route ID"}, status=400)
    
    def delete(self, request, bus_id):
        """Delete a bus"""
        if not (_is_operator_user(request.user) or _is_admin_user(request.user)):
            return Response(
                {"error": "Bus operator or admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            bus = self._get_bus(request, bus_id)
            bus.delete()
            return Response({"message": "Bus deleted successfully"})
        except Bus.DoesNotExist:
            return Response({"error": "Bus not found"}, status=404)


@method_decorator(csrf_exempt, name="dispatch")
class BusStopManagementView(APIView):
    """Bus operator stop management using normalized stop records."""

    permission_classes = [permissions.IsAuthenticated]

    def _get_bus(self, request, bus_id):
        return _get_bus_from_identifier(bus_id, _resolve_bus_queryset_for_user(request.user))

    def get(self, request, bus_id):
        if not (_is_operator_user(request.user) or _is_admin_user(request.user)):
            return Response(
                {"error": "Bus operator or admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            bus = self._get_bus(request, bus_id)
        except Bus.DoesNotExist:
            return Response({"error": "Bus not found"}, status=404)

        stops = _get_route_stop_queryset(bus.route, bus)
        return Response(
            {
                "bus": BusSerializer(bus).data,
                "route": RouteSerializer(bus.route).data,
                "count": stops.count(),
                "stops": StopSerializer(stops, many=True).data,
            }
        )

    def post(self, request, bus_id):
        if not (_is_operator_user(request.user) or _is_admin_user(request.user)):
            return Response(
                {"error": "Bus operator or admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            bus = self._get_bus(request, bus_id)
        except Bus.DoesNotExist:
            return Response({"error": "Bus not found"}, status=404)

        route_id = request.data.get("route_id")
        if route_id and str(bus.route_id) != str(route_id):
            return Response(
                {"error": "Selected route does not match the bus route"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        stops_payload = request.data.get("stops", [])
        if not isinstance(stops_payload, list) or not stops_payload:
            return Response(
                {"error": "A non-empty stops list is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = StopManagementSerializer(data=stops_payload, many=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        seen_sequences = set()
        for stop_data in serializer.validated_data:
            sequence_order = stop_data["sequence_order"]
            if sequence_order in seen_sequences:
                return Response(
                    {"error": "Duplicate sequence_order values are not allowed"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            seen_sequences.add(sequence_order)

        active_stop_ids = []
        with transaction.atomic():
            for stop_data in serializer.validated_data:
                stop_id = stop_data.pop("id", None)
                if stop_id:
                    stop = Stop.objects.filter(
                        id=stop_id,
                        route=bus.route,
                        bus=bus,
                    ).first()
                    if stop:
                        for field, value in stop_data.items():
                            setattr(stop, field, value)
                        stop.save()
                        active_stop_ids.append(stop.id)
                        continue

                stop, _ = Stop.objects.update_or_create(
                    route=bus.route,
                    bus=bus,
                    sequence_order=stop_data["sequence_order"],
                    defaults=stop_data,
                )
                active_stop_ids.append(stop.id)

            Stop.objects.filter(route=bus.route, bus=bus).exclude(id__in=active_stop_ids).update(
                is_active=False
            )

        stops = _get_route_stop_queryset(bus.route, bus)
        return Response(
            {
                "message": "Stops saved successfully",
                "count": stops.count(),
                "stops": StopSerializer(stops, many=True).data,
            }
        )


@method_decorator(csrf_exempt, name="dispatch")
class StopStatusUpdateView(APIView):
    """Update real-time status for a stop."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, stop_id):
        if not (_is_operator_user(request.user) or _is_admin_user(request.user)):
            return Response(
                {"error": "Bus operator or admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            stop = Stop.objects.select_related("bus__agency", "route__agency").get(id=stop_id)
        except Stop.DoesNotExist:
            return Response({"error": "Stop not found"}, status=404)

        if not _is_admin_user(request.user):
            agency = _get_agency_for_user(request.user)
            stop_agency = stop.bus.agency if stop.bus_id else stop.route.agency
            if not agency or stop_agency != agency:
                return Response(
                    {"error": "You do not have permission to update this stop"},
                    status=status.HTTP_403_FORBIDDEN,
                )

        serializer = StopStatusUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        stop.status = serializer.validated_data["status"]
        actual_reaching_time = serializer.validated_data.get("actual_reaching_time")
        if actual_reaching_time:
            stop.actual_reaching_time = actual_reaching_time
        elif stop.status == "reached":
            stop.actual_reaching_time = timezone.now()
        stop.save()

        notification_result = _notify_passengers_for_stop_update(stop)

        return Response(
            {
                "message": "Stop status updated successfully",
                "stop": StopSerializer(stop).data,
                "notified_users": notification_result["notified_users"],
                "schedule_id": notification_result["schedule_id"],
            }
        )

    patch = post


@method_decorator(csrf_exempt, name="dispatch")
class OwnerBookingsView(APIView):
    """Dedicated booking list for bus operators."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if not (_is_operator_user(request.user) or _is_admin_user(request.user)):
            return Response(
                {"error": "Bus operator or admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )

        bookings = Booking.objects.select_related(
            "schedule",
            "schedule__bus",
            "schedule__bus__route",
            "user",
        ).order_by("-booking_time")

        if not _is_admin_user(request.user):
            agency = _get_agency_for_user(request.user)
            if not agency:
                return Response({"count": 0, "bookings": []})
            bookings = bookings.filter(schedule__bus__agency=agency)
        elif request.GET.get("agency_id"):
            bookings = bookings.filter(schedule__bus__agency_id=request.GET.get("agency_id"))

        if request.GET.get("booking_status"):
            bookings = bookings.filter(booking_status=request.GET.get("booking_status"))
        if request.GET.get("bus_id"):
            try:
                bus = _get_bus_from_identifier(request.GET.get("bus_id"))
                bookings = bookings.filter(schedule__bus=bus)
            except Bus.DoesNotExist:
                bookings = Booking.objects.none()

        serializer = BookingSerializer(bookings, many=True)
        return Response({"count": bookings.count(), "bookings": serializer.data})


@method_decorator(csrf_exempt, name="dispatch")
class OwnerUpcomingTripsView(APIView):
    """Upcoming trips with live occupancy, pricing, and demand context for operators."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if not (_is_operator_user(request.user) or _is_admin_user(request.user)):
            return Response(
                {"error": "Bus operator or admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            requested_limit = int(request.GET.get("limit", 20))
        except (TypeError, ValueError):
            requested_limit = 20
        limit = max(1, min(requested_limit, 50))

        schedules = list(_get_owner_schedule_queryset(request, upcoming_only=True)[:limit])
        trips = []
        for schedule in schedules:
            pricing_preview = _build_pricing_preview(schedule, request.user)
            demand_forecast = ml_loader.predict_demand(
                source=schedule.bus.route.source,
                destination=schedule.bus.route.destination,
                travel_date=schedule.departure_time.date(),
            )
            seats_configured = Seat.objects.filter(bus=schedule.bus, is_active=True).count()
            trips.append(
                {
                    "schedule_id": str(schedule.id),
                    "bus_id": str(schedule.bus_id),
                    "bus_number": schedule.bus.bus_number,
                    "bus_type": schedule.bus.bus_type,
                    "route": {
                        "id": str(schedule.bus.route_id),
                        "source": schedule.bus.route.source,
                        "destination": schedule.bus.route.destination,
                        "departure_time": schedule.departure_time.isoformat(),
                        "arrival_time": schedule.arrival_time.isoformat(),
                        "frequency": schedule.bus.route.frequency,
                    },
                    "available_seats": schedule.available_seats,
                    "total_seats": schedule.bus.total_seats,
                    "occupancy_rate": round(float(schedule.occupancy_rate), 2),
                    "current_price": pricing_preview.get("final_price", float(schedule.base_price)),
                    "base_price": float(schedule.base_price),
                    "demand_level": demand_forecast.get("demand_level"),
                    "predicted_demand": demand_forecast.get("predicted_demand"),
                    "demand_confidence": demand_forecast.get("confidence"),
                    "amenities": list(schedule.bus.amenities or []),
                    "configured_seats": seats_configured,
                    "seat_inventory_configured": seats_configured > 0,
                }
            )

        return Response(
            {
                "count": len(trips),
                "upcoming_trips": trips,
            }
        )


@method_decorator(csrf_exempt, name="dispatch")
class OwnerDemandForecastView(APIView):
    """Route-level demand forecast for bus operators using the real ML demand model."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if not (_is_operator_user(request.user) or _is_admin_user(request.user)):
            return Response(
                {"error": "Bus operator or admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            requested_days = int(request.GET.get("days", 7))
        except (TypeError, ValueError):
            requested_days = 7
        forecast_days = max(3, min(requested_days, 14))

        schedules = _get_owner_schedule_queryset(request, upcoming_only=False)
        buses = Bus.objects.filter(id__in=schedules.values_list("bus_id", flat=True).distinct()).select_related("route")
        route_map = {}
        for bus in buses:
            route = bus.route
            if not route:
                continue
            route_map.setdefault(
                str(route.id),
                {
                    "route_id": str(route.id),
                    "route_label": f"{route.source} -> {route.destination}",
                    "source": route.source,
                    "destination": route.destination,
                    "buses_assigned": 0,
                    "total_capacity": 0,
                    "base_fare": float(route.base_fare),
                },
            )
            route_map[str(route.id)]["buses_assigned"] += 1
            route_map[str(route.id)]["total_capacity"] += int(bus.total_seats or 0)

        today = timezone.localdate()
        forecasts = []
        for route_data in route_map.values():
            daily_predictions = []
            for offset in range(1, forecast_days + 1):
                travel_date = today + timedelta(days=offset)
                prediction = ml_loader.predict_demand(
                    source=route_data["source"],
                    destination=route_data["destination"],
                    travel_date=travel_date,
                )
                daily_predictions.append(
                    {
                        "travel_date": travel_date.isoformat(),
                        "predicted_demand": prediction.get("predicted_demand"),
                        "demand_level": prediction.get("demand_level"),
                        "confidence": prediction.get("confidence"),
                        "model_used": prediction.get("model_used"),
                    }
                )

            peak_days = [
                item for item in daily_predictions if item["demand_level"] in {"High", "Very_High"}
            ]
            suggested_extra_buses = 1 if peak_days and route_data["buses_assigned"] > 0 else 0
            forecasts.append(
                {
                    **route_data,
                    "peak_travel_dates": [item["travel_date"] for item in peak_days],
                    "suggested_extra_buses": suggested_extra_buses,
                    "forecast": daily_predictions,
                }
            )

        forecasts.sort(
            key=lambda item: max(
                (entry.get("predicted_demand") or 0 for entry in item["forecast"]),
                default=0,
            ),
            reverse=True,
        )

        return Response(
            {
                "generated_at": timezone.now().isoformat(),
                "forecast_days": forecast_days,
                "routes": forecasts,
            }
        )



@method_decorator(csrf_exempt, name='dispatch')
class BusOwnerStatsView(APIView):
    """Stats for a specific bus owner"""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if not (_is_operator_user(request.user) or _is_admin_user(request.user)):
            return Response(
                {"error": "Bus operator or admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            buses = Bus.objects.filter(is_active=True)
            if _is_admin_user(request.user) and request.GET.get("agency_id"):
                buses = buses.filter(agency_id=request.GET.get("agency_id"))
            elif not _is_admin_user(request.user):
                agency = _get_agency_for_user(request.user)
                if not agency:
                    raise BusAgency.DoesNotExist
                buses = buses.filter(agency=agency)

            schedules = BusSchedule.objects.filter(bus__in=buses, is_active=True)
            confirmed_bookings = Booking.objects.filter(
                schedule__in=schedules, booking_status="confirmed"
            )

            today = timezone.now().date()
            start_of_month = today.replace(day=1)
            week_start = today - timedelta(days=today.weekday())

            monthly_revenue = (
                confirmed_bookings.filter(booking_time__date__gte=start_of_month)
                .aggregate(total=Sum("final_price"))
                .get("total")
                or 0
            )
            weekly_revenue = (
                confirmed_bookings.filter(booking_time__date__gte=week_start)
                .aggregate(total=Sum("final_price"))
                .get("total")
                or 0
            )
            today_revenue = (
                confirmed_bookings.filter(booking_time__date=today)
                .aggregate(total=Sum("final_price"))
                .get("total")
                or 0
            )
            base_fare_month_total = (
                confirmed_bookings.filter(booking_time__date__gte=start_of_month)
                .aggregate(total=Sum("base_fare"))
                .get("total")
                or 0
            )

            total_bookings = confirmed_bookings.count()
            today_bookings = confirmed_bookings.filter(booking_time__date=today).count()

            total_capacity = sum(bus.total_seats for bus in buses)
            total_available = sum(schedule.available_seats for schedule in schedules)
            total_booked_seats = max(total_capacity - total_available, 0)
            avg_occ = (
                (total_booked_seats / total_capacity) * 100 if total_capacity > 0 else 0
            )

            high_demand_routes = schedules.filter(
                available_seats__lte=10
            ).values("bus__route").distinct().count()

            return Response(
                {
                    "total_buses": buses.count(),
                    "active_routes": buses.values("route").distinct().count(),
                    "today_bookings": today_bookings,
                    "total_bookings": total_bookings,
                    "monthly_revenue": float(monthly_revenue),
                    "weekly_revenue": float(weekly_revenue),
                    "daily_revenue": float(today_revenue),
                    "total_revenue": float(
                        confirmed_bookings.aggregate(total=Sum("final_price")).get("total")
                        or 0
                    ),
                    "base_fare_month_total": float(base_fare_month_total),
                    "available_seats": total_available,
                    "avg_occupancy": round(avg_occ, 2),
                    "high_demand_routes": high_demand_routes,
                }
            )
        except BusAgency.DoesNotExist:
            return Response(
                {
                    "total_buses": 0,
                    "active_routes": 0,
                    "today_bookings": 0,
                    "total_bookings": 0,
                    "monthly_revenue": 0.0,
                    "weekly_revenue": 0.0,
                    "daily_revenue": 0.0,
                    "total_revenue": 0.0,
                    "base_fare_month_total": 0.0,
                    "available_seats": 0,
                    "avg_occupancy": 0,
                    "high_demand_routes": 0,
                }
            )
        except Exception as e:
            return Response({"error": str(e)}, status=500)

@method_decorator(csrf_exempt, name='dispatch')
class BusOwnerPaymentsView(APIView):
    """Payment records for a bus owner"""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if not (_is_operator_user(request.user) or _is_admin_user(request.user)):
            return Response(
                {"error": "Bus operator or admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            buses = Bus.objects.all()
            if _is_admin_user(request.user) and request.GET.get("agency_id"):
                buses = buses.filter(agency_id=request.GET.get("agency_id"))
            elif not _is_admin_user(request.user):
                agency = _get_agency_for_user(request.user)
                if not agency:
                    raise BusAgency.DoesNotExist
                buses = buses.filter(agency=agency)
            schedules = BusSchedule.objects.filter(bus__in=buses)
            bookings = Booking.objects.filter(schedule__in=schedules)
            payments = Payment.objects.filter(booking__in=bookings)

            serializer = PaymentSerializer(payments, many=True)
            return Response(serializer.data)
        except BusAgency.DoesNotExist:
            return Response([])

@method_decorator(csrf_exempt, name='dispatch')
class BusSeatAvailabilityView(APIView):
    """Get or update normalized seat inventory for a bus."""

    permission_classes = [permissions.IsAuthenticated]

    def _get_bus(self, request, bus_id):
        return _get_bus_from_identifier(bus_id, _resolve_bus_queryset_for_user(request.user))

    def _seat_inventory_response(self, bus):
        _ensure_bus_seat_inventory(bus)
        schedule = BusSchedule.objects.filter(bus=bus, is_active=True).order_by("-departure_time").first()
        occupied_seats = _get_occupied_seats(schedule) if schedule else []
        woman_occupied_seat_map = (
            _get_woman_occupied_seat_map(schedule)
            if schedule
            else {}
        )
        dynamic_women_only_seats = (
            _get_dynamic_women_only_seat_map(schedule, occupied_seats=occupied_seats)
            if schedule
            else {}
        )
        seat_queryset = Seat.objects.filter(bus=bus).order_by(
            "row_number",
            "column_number",
            "seat_number",
        )
        seats = []
        for seat in seat_queryset:
            seat_data = SeatSerializer(seat).data
            seat_data["is_occupied"] = seat.seat_number in occupied_seats
            seat_data["is_woman_occupied"] = (
                seat.seat_number in woman_occupied_seat_map
            )
            seat_data["is_dynamic_women_only"] = (
                seat.seat_number in dynamic_women_only_seats
            )
            seat_data["is_pink_seat"] = (
                seat_data.get("is_pink_seat")
                or seat.seat_number in dynamic_women_only_seats
                or seat.seat_number in woman_occupied_seat_map
            )
            if seat_data["is_dynamic_women_only"]:
                seat_data["is_pink_seat"] = True
                seat_data["seat_type"] = "ladies_only"
            seats.append(seat_data)

        active_seat_count = seat_queryset.filter(is_active=True).count()
        available_seats = schedule.available_seats if schedule else bus.total_seats
        booked_seats = (
            max(bus.total_seats - available_seats, 0)
            if schedule
            else len(occupied_seats)
        )
        occupancy = (
            round((booked_seats / bus.total_seats) * 100, 2)
            if bus.total_seats > 0
            else 0
        )

        return {
            "bus": BusSerializer(bus).data,
            "schedule_id": str(schedule.id) if schedule else None,
            "total_seats": bus.total_seats,
            "configured_seats": active_seat_count,
            "available_seats": available_seats,
            "booked_seats": booked_seats,
            "occupancy": occupancy,
            "occupied_seats": occupied_seats,
            "booked_women_seat_numbers": sorted(
                woman_occupied_seat_map.keys(),
                key=_seat_sort_key,
            ),
            "dynamic_women_only_seats": sorted(
                dynamic_women_only_seats.keys(),
                key=_seat_sort_key,
            ),
            "seat_inventory_configured": active_seat_count > 0,
            "capacity_warning": (
                "Configured active seats do not match bus total_seats"
                if active_seat_count and active_seat_count != bus.total_seats
                else None
            ),
            "seats": seats,
        }

    def get(self, request, bus_id):
        if not (_is_operator_user(request.user) or _is_admin_user(request.user)):
            return Response(
                {"error": "Bus operator or admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            bus = self._get_bus(request, bus_id)
            return Response(self._seat_inventory_response(bus))
        except Bus.DoesNotExist:
            return Response({"error": "Bus not found"}, status=404)
        except Exception as e:
            return Response({"error": str(e)}, status=500)

    def post(self, request, bus_id):
        if not (_is_operator_user(request.user) or _is_admin_user(request.user)):
            return Response(
                {"error": "Bus operator or admin access required"},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            bus = self._get_bus(request, bus_id)
            seats_payload = request.data.get("seats")
            if seats_payload is None and request.data.get("seat_number"):
                seats_payload = [request.data]
            if not isinstance(seats_payload, list) or not seats_payload:
                return Response(
                    {"error": "A non-empty seats list is required"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            serializer = SeatManagementSerializer(data=seats_payload, many=True)
            if not serializer.is_valid():
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

            deactivate_missing = str(request.data.get("deactivate_missing", "false")).lower() == "true"
            sync_total_seats = str(request.data.get("sync_total_seats", "false")).lower() == "true"
            updated_seat_ids = []

            with transaction.atomic():
                for seat_data in serializer.validated_data:
                    seat_id = seat_data.pop("id", None)
                    if seat_id:
                        seat = Seat.objects.filter(id=seat_id, bus=bus).first()
                        if seat:
                            for field, value in seat_data.items():
                                setattr(seat, field, value)
                            seat.save()
                            updated_seat_ids.append(seat.id)
                            continue

                    seat, _ = Seat.objects.update_or_create(
                        bus=bus,
                        seat_number=seat_data["seat_number"],
                        defaults=seat_data,
                    )
                    updated_seat_ids.append(seat.id)

                if deactivate_missing:
                    Seat.objects.filter(bus=bus).exclude(id__in=updated_seat_ids).update(is_active=False)

                if sync_total_seats:
                    active_seat_count = Seat.objects.filter(bus=bus, is_active=True).count()
                    bus.total_seats = active_seat_count
                    bus.save(update_fields=["total_seats"])
                    BusSchedule.objects.filter(
                        bus=bus,
                        available_seats__gt=active_seat_count,
                    ).update(available_seats=active_seat_count)

            return Response(
                {
                    "message": "Seat inventory updated successfully",
                    **self._seat_inventory_response(bus),
                }
            )
        except Bus.DoesNotExist:
            return Response({"error": "Bus not found"}, status=404)
        except Exception as e:
            return Response({"error": str(e)}, status=500)
class GetPriceView(APIView):
    """Endpoint for retrieving the dynamic price for a specific route and journey date."""
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        route_id = request.query_params.get("route_id")
        journey_date_str = request.query_params.get("journey_date")

        if not route_id or not journey_date_str:
            return Response(
                {"error": "route_id and journey_date are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            journey_date = datetime.strptime(journey_date_str, "%Y-%m-%d").date()
            # Try to find a schedule first for higher accuracy
            schedule = BusSchedule.objects.filter(
                bus__route_id=route_id,
                departure_time__date=journey_date,
                is_active=True
            ).first()

            pricing_service = DynamicPricingService()

            if schedule:
                price_info = pricing_service.calculate_dynamic_price(str(schedule.id))
                return Response({
                    "base_price": price_info["base_price"],
                    "multiplier": price_info["multiplier"],
                    "final_price": price_info["final_price"],
                    "reason": price_info["reason"]
                })

            # If no schedule, use the logic directly on the route base fare
            route = Route.objects.get(id=route_id)
            base_price = float(route.base_fare)

            # Nearest peak day logic
            peak_day = PeakDay.objects.filter(
                date__gte=journey_date, 
                is_active=True
            ).order_by("date").first()

            if not peak_day:
                return Response({
                    "base_price": base_price,
                    "multiplier": 1.0,
                    "final_price": base_price,
                    "reason": "Base price (no upcoming peak days)"
                })

            days_diff = (peak_day.date - journey_date).days
            rule = PricingRule.objects.filter(
                min_days__lte=days_diff,
                max_days__gte=days_diff,
                is_active=True
            ).order_by("-priority", "id").first()

            if not rule:
                return Response({
                    "base_price": base_price,
                    "multiplier": 1.0,
                    "final_price": base_price,
                    "reason": f"Base price ({days_diff} days to {peak_day.event_name})"
                })

            multiplier = float(peak_day.multiplier_override if peak_day.multiplier_override else rule.multiplier)
            final_price = round(base_price * multiplier, 2)

            return Response({
                "base_price": base_price,
                "multiplier": multiplier,
                "final_price": final_price,
                "reason": f"Peak Pricing: {rule.rule_name} ({days_diff} days to {peak_day.event_name})"
            })

        except Route.DoesNotExist:
            return Response({"error": "Route not found"}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class PeakDayViewSet(viewsets.ModelViewSet):
    """ViewSet for managing peak travel days."""
    queryset = PeakDay.objects.all().order_by("-date")
    serializer_class = PeakDaySerializer
    permission_classes = [IsAuthenticated]


class PricingRuleViewSet(viewsets.ModelViewSet):
    """ViewSet for managing dynamic pricing rules."""
    queryset = PricingRule.objects.all().order_by("-priority")
    serializer_class = PricingRuleSerializer
    permission_classes = [IsAuthenticated]
