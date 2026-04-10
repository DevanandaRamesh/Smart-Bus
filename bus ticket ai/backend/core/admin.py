from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.html import format_html

from .models import (
    Booking,
    Bus,
    BusAgency,
    BusOperator,
    BusSchedule,
    Cancellation,
    FavoriteBus,
    FraudAlert,
    LoyaltyPoints,
    Membership,
    MembershipPayment,
    Notification,
    Payment,
    PeakDay,
    PricingRule,
    Route,
    SavedRoute,
    Seat,
    Stop,
    SystemAnalytics,
    User,
    WomenSafetyAlert,
    WomenSafetyResource,
)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = (
        "email",
        "username",
        "membership_type",
        "loyalty_points",
        "is_verified",
        "created_at",
    )
    list_filter = ("membership_type", "is_verified", "is_staff", "created_at")
    search_fields = ("email", "username", "phone")
    ordering = ("-created_at",)

    fieldsets = (
        (None, {"fields": ("username", "password")}),
        (
            "Personal info",
            {"fields": ("first_name", "last_name", "email", "phone", "date_of_birth")},
        ),
        (
            "Membership",
            {"fields": ("membership_type", "loyalty_points", "is_verified")},
        ),
        (
            "Permissions",
            {
                "fields": (
                    "role",
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        (
            "Important dates",
            {"fields": ("last_login", "date_joined", "created_at", "updated_at")},
        ),
    )

    readonly_fields = ("created_at", "updated_at", "date_joined")


@admin.register(BusOperator)
class BusOperatorAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "business_name",
        "verification_status",
        "is_active",
        "created_at",
    )
    list_filter = ("verification_status", "is_active", "created_at")
    search_fields = ("user__email", "business_name", "support_phone", "license_number")
    filter_horizontal = ("agencies",)
    readonly_fields = ("created_at", "updated_at", "verified_at")


@admin.register(BusAgency)
class BusAgencyAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "owner",
        "contact_email",
        "contact_phone",
        "rating",
        "is_active",
        "created_at",
    )
    list_filter = ("is_active", "created_at")
    search_fields = ("name", "contact_email", "owner__email")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = (
        "source",
        "destination",
        "agency",
        "distance",
        "duration",
        "base_fare",
        "is_active",
    )
    list_filter = ("is_active", "created_at", "agency")
    search_fields = ("source", "destination", "agency__name")
    readonly_fields = ("created_at", "updated_at")


@admin.register(SavedRoute)
class SavedRouteAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "source",
        "destination",
        "route",
        "created_from_booking",
        "last_used_at",
    )
    list_filter = ("created_from_booking", "created_at")
    search_fields = ("user__email", "source", "destination")
    readonly_fields = ("created_at", "updated_at", "last_used_at")


@admin.register(FavoriteBus)
class FavoriteBusAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "bus",
        "view_count",
        "last_viewed_at",
        "created_at",
    )
    list_filter = ("created_at", "updated_at")
    search_fields = ("user__email", "bus__bus_number", "bus__route__source", "bus__route__destination")
    readonly_fields = ("created_at", "updated_at", "last_viewed_at")


@admin.register(Stop)
class StopAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "route",
        "bus",
        "sequence_order",
        "expected_reaching_time",
        "status",
        "is_active",
    )
    list_filter = ("status", "is_active", "route", "bus")
    search_fields = ("name", "route__source", "route__destination", "bus__bus_number")
    ordering = ("route", "sequence_order")
    readonly_fields = ("created_at", "updated_at", "actual_reaching_time")


@admin.register(Bus)
class BusAdmin(admin.ModelAdmin):
    list_display = (
        "bus_number",
        "agency",
        "route",
        "bus_type",
        "total_seats",
        "per_person_charge",
        "comfort_level",
        "is_active",
    )
    list_filter = ("bus_type", "comfort_level", "is_active", "agency")
    search_fields = (
        "bus_number",
        "agency__name",
        "route__source",
        "route__destination",
    )
    readonly_fields = ("created_at", "updated_at")


@admin.register(Seat)
class SeatAdmin(admin.ModelAdmin):
    list_display = (
        "seat_number",
        "bus",
        "seat_type",
        "deck",
        "is_window",
        "is_pink_seat",
        "is_active",
    )
    list_filter = ("seat_type", "deck", "is_window", "is_pink_seat", "is_active")
    search_fields = ("seat_number", "bus__bus_number")
    ordering = ("bus", "row_number", "column_number", "seat_number")
    readonly_fields = ("created_at", "updated_at")


@admin.register(BusSchedule)
class BusScheduleAdmin(admin.ModelAdmin):
    list_display = (
        "bus",
        "departure_time",
        "arrival_time",
        "available_seats",
        "base_price",
        "occupancy_rate",
        "is_active",
    )
    list_filter = ("is_active", "departure_time")
    search_fields = ("bus__bus_number", "bus__route__source", "bus__route__destination")
    readonly_fields = ("created_at", "updated_at")

    def occupancy_rate(self, obj):
        return f"{obj.occupancy_rate:.1f}%"

    occupancy_rate.short_description = "Occupancy Rate"


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "plan_type",
        "discount_percentage",
        "status",
        "started_at",
        "expires_at",
    )
    list_filter = ("plan_type", "status", "auto_renew")
    search_fields = ("user__email",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(MembershipPayment)
class MembershipPaymentAdmin(admin.ModelAdmin):
    list_display = (
        "transaction_id",
        "user",
        "plan_type",
        "payment_method",
        "amount",
        "is_successful",
        "payment_time",
    )
    list_filter = ("plan_type", "payment_method", "is_successful", "payment_time")
    search_fields = ("transaction_id", "user__email")
    readonly_fields = ("payment_time",)


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "booking_reference",
        "user",
        "passenger_name",
        "schedule",
        "final_price",
        "booking_status",
        "payment_status",
        "booking_time",
    )
    list_filter = ("booking_status", "payment_status", "booking_time")
    search_fields = (
        "booking_reference",
        "passenger_name",
        "passenger_email",
        "user__email",
    )
    readonly_fields = ("booking_reference", "booking_time", "updated_at")

    fieldsets = (
        (
            "Booking Info",
            {
                "fields": (
                    "user",
                    "schedule",
                    "booking_reference",
                    "passenger_name",
                    "passenger_email",
                    "passenger_phone",
                )
            },
        ),
        (
            "Seat and Pricing",
            {
                "fields": (
                    "seat_numbers",
                    "base_fare",
                    "dynamic_price",
                    "discount_amount",
                    "final_price",
                    "pricing_context",
                )
            },
        ),
        (
            "Status",
            {"fields": ("booking_status", "payment_status", "loyalty_points_earned")},
        ),
        ("Timestamps", {"fields": ("booking_time", "updated_at")}),
    )


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "transaction_id",
        "booking",
        "payment_method",
        "amount",
        "is_successful",
        "payment_time",
    )
    list_filter = ("payment_method", "is_successful", "payment_time")
    search_fields = ("transaction_id", "booking__booking_reference")
    readonly_fields = ("payment_time",)


@admin.register(Cancellation)
class CancellationAdmin(admin.ModelAdmin):
    list_display = (
        "booking",
        "cancelled_by",
        "refund_amount",
        "cancellation_fee",
        "refund_status",
        "cancelled_at",
    )
    list_filter = ("refund_status", "cancelled_at")
    search_fields = ("booking__booking_reference", "cancelled_by__email", "reason")
    readonly_fields = ("cancelled_at", "updated_at")


@admin.register(LoyaltyPoints)
class LoyaltyPointsAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "transaction_type",
        "points",
        "balance_after",
        "booking",
        "created_at",
    )
    list_filter = ("transaction_type", "created_at")
    search_fields = ("user__email", "booking__booking_reference", "description")
    readonly_fields = ("created_at",)


@admin.register(FraudAlert)
class FraudAlertAdmin(admin.ModelAdmin):
    list_display = (
        "alert_type",
        "severity_badge",
        "risk_score",
        "user",
        "booking",
        "is_resolved",
        "created_at",
    )
    list_filter = ("alert_type", "severity", "is_resolved", "created_at")
    search_fields = ("user__email", "booking__booking_reference", "description")
    readonly_fields = ("created_at", "resolved_at")

    def severity_badge(self, obj):
        colors = {
            "low": "green",
            "medium": "orange",
            "high": "red",
            "critical": "darkred",
        }
        color = colors.get(obj.severity, "black")
        return format_html(
            '<span style="color: {};">{}</span>',
            color,
            obj.severity.upper(),
        )

    severity_badge.short_description = "Severity"


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "user",
        "notification_type",
        "is_read",
        "email_sent",
        "created_at",
    )
    list_filter = ("notification_type", "is_read", "email_sent", "created_at")
    search_fields = ("title", "user__email", "message")
    readonly_fields = ("created_at", "read_at")


@admin.register(SystemAnalytics)
class SystemAnalyticsAdmin(admin.ModelAdmin):
    list_display = (
        "date",
        "total_bookings",
        "total_revenue",
        "average_fare",
        "occupancy_rate",
        "fraud_attempts",
        "active_users",
    )
    list_filter = ("date",)
    readonly_fields = ("created_at",)

    def has_add_permission(self, request):
        return False


@admin.register(WomenSafetyAlert)
class WomenSafetyAlertAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "alert_type",
        "severity",
        "status",
        "created_at",
    )
    list_filter = ("alert_type", "severity", "status", "created_at")
    search_fields = ("user__email", "description", "contact_number")
    readonly_fields = ("created_at", "resolved_at")


@admin.register(WomenSafetyResource)
class WomenSafetyResourceAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "resource_type",
        "contact_number",
        "is_24_7",
        "is_active",
        "priority",
    )
    list_filter = ("resource_type", "is_24_7", "is_active")
    search_fields = ("name", "contact_number", "address")
    readonly_fields = ("created_at", "updated_at")


@admin.register(PeakDay)
class PeakDayAdmin(admin.ModelAdmin):
    list_display = ("date", "event_name", "type", "multiplier_override", "is_active")
    list_filter = ("type", "is_active", "date")
    search_fields = ("event_name",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(PricingRule)
class PricingRuleAdmin(admin.ModelAdmin):
    list_display = (
        "rule_name",
        "min_days",
        "max_days",
        "multiplier",
        "priority",
        "is_active",
    )
    list_filter = ("is_active", "created_at")
    search_fields = ("rule_name",)
    readonly_fields = ("created_at", "updated_at")

    fieldsets = (
        ("Rule Info", {"fields": ("rule_name", "priority", "is_active")}),
        (
            "Rule Configuration",
            {"fields": ("min_days", "max_days", "multiplier")},
        ),
        ("Timestamps", {"fields": ("created_at", "updated_at")}),
    )
