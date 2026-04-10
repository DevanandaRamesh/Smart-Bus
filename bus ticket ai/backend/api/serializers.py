from rest_framework import serializers
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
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
)
import uuid


class UserRegistrationSerializer(serializers.ModelSerializer):
    """Serializer for user registration"""

    username = serializers.CharField(required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, validators=[validate_password])
    password_confirm = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = (
            "email",
            "username",
            "password",
            "password_confirm",
            "first_name",
            "last_name",
            "gender",
            "role",
            "phone",
            "date_of_birth",
        )

    def validate(self, attrs):
        email = str(attrs.get("email", "")).strip().lower()
        username = str(attrs.get("username", "")).strip()
        role = attrs.get("role") or "user"

        if role == "admin":
            raise serializers.ValidationError(
                {"role": "Admin accounts cannot be created from the public registration form."}
            )

        if not email:
            raise serializers.ValidationError({"email": "Email is required"})

        if not username:
            username = email

        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError({"email": "An account with this email already exists"})

        if User.objects.filter(username__iexact=username).exists():
            raise serializers.ValidationError({"username": "This username is already taken"})

        attrs["email"] = email
        attrs["username"] = username

        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Passwords don't match"})
        return attrs

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        user = User.objects.create_user(**validated_data)

        # Only actual admins should inherit Django staff permissions.
        user.is_staff = user.role == "admin"
        user.save(update_fields=["is_staff"])

        return user


class UserLoginSerializer(serializers.Serializer):
    """Serializer for user login"""

    email = serializers.EmailField()
    password = serializers.CharField()

    def validate(self, attrs):
        email = str(attrs.get("email", "")).strip().lower()
        password = attrs.get("password")

        if email and password:
            try:
                user_obj = User.objects.get(email__iexact=email)
                user = authenticate(username=user_obj.username, password=password)
            except User.DoesNotExist:
                user = None

            if not user:
                raise serializers.ValidationError({"error": "Invalid email or password"})
            if not user.is_active:
                raise serializers.ValidationError({"error": "User account is disabled"})
            attrs["email"] = email
            attrs["user"] = user
        else:
            raise serializers.ValidationError({"error": "Must include email and password"})

        return attrs


class UserProfileSerializer(serializers.ModelSerializer):
    """Serializer for user profile"""

    membership_discount = serializers.ReadOnlyField()

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "username",
            "first_name",
            "last_name",
            "gender",
            "role",
            "phone",
            "membership_type",
            "loyalty_points",
            "membership_discount",
            "is_verified",
            "is_staff",
            "is_superuser",
            "date_of_birth",
            "profile_picture",
            "created_at",
        )
        read_only_fields = (
            "id",
            "loyalty_points",
            "membership_discount",
            "is_verified",
            "created_at",
        )


class BusAgencySerializer(serializers.ModelSerializer):
    """Serializer for bus agency"""

    class Meta:
        model = BusAgency
        fields = (
            "id",
            "name",
            "contact_email",
            "contact_phone",
            "address",
            "rating",
            "is_active",
        )


class RouteSerializer(serializers.ModelSerializer):
    """Serializer for bus routes"""

    class Meta:
        model = Route
        fields = "__all__"
        read_only_fields = ["agency"]




class BusSerializer(serializers.ModelSerializer):
    """Serializer for bus information"""

    agency = BusAgencySerializer(read_only=True)
    route = RouteSerializer(read_only=True)

    class Meta:
        model = Bus
        fields = (
            "id",
            "agency",
            "route",
            "bus_number",
            "bus_type",
            "total_seats",
            "per_person_charge",
            "comfort_level",
            "amenities",
        )


class BusScheduleSerializer(serializers.ModelSerializer):
    """Serializer for bus schedules"""

    bus = BusSerializer(read_only=True)
    occupancy_rate = serializers.ReadOnlyField()
    seats_remaining = serializers.ReadOnlyField()

    class Meta:
        model = BusSchedule
        fields = (
            "id",
            "bus",
            "departure_time",
            "arrival_time",
            "available_seats",
            "base_price",
            "occupancy_rate",
            "seats_remaining",
            "is_active",
        )


class SimplePaymentSerializer(serializers.ModelSerializer):
    """Simple serializer for payment information to avoid circularity."""
    class Meta:
        model = Payment
        fields = (
            "id",
            "payment_method",
            "transaction_id",
            "amount",
            "payment_time",
            "is_successful",
        )

class BookingSerializer(serializers.ModelSerializer):
    """Serializer for booking information"""

    user = UserProfileSerializer(read_only=True)
    schedule = BusScheduleSerializer(read_only=True)
    total_discount = serializers.ReadOnlyField()
    payment = SimplePaymentSerializer(read_only=True)
    cancellation_reference = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = (
            "id",
            "user",
            "schedule",
            "booking_reference",
            "passenger_name",
            "passenger_email",
            "passenger_phone",
            "seat_numbers",
            "base_fare",
            "dynamic_price",
            "discount_amount",
            "final_price",
            "pricing_context",
            "total_discount",
            "booking_status",
            "payment_status",
            "payment",
            "cancellation_reference",
            "loyalty_points_earned",
            "booking_time",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "booking_reference",
            "user",
            "pricing_context",
            "loyalty_points_earned",
            "booking_time",
            "updated_at",
        )

    def get_cancellation_reference(self, obj):
        cancellation = getattr(obj, "cancellation_record", None)
        return cancellation.cancellation_reference if cancellation else None


class CreateBookingSerializer(serializers.ModelSerializer):
    """Serializer for creating bookings"""

    schedule_id = serializers.UUIDField(write_only=True)
    passenger_gender = serializers.ChoiceField(
        choices=User.GENDER_CHOICES,
        required=False,
        allow_null=True,
        allow_blank=True,
    )
    payment_method = serializers.ChoiceField(
        choices=Payment.PAYMENT_METHODS,
        required=False,
        default="upi",
    )

    class Meta:
        model = Booking
        fields = (
            "schedule_id",
            "passenger_name",
            "passenger_email",
            "passenger_phone",
            "passenger_gender",
            "seat_numbers",
            "payment_method",
        )

    def validate_seat_numbers(self, value):
        if not value:
            raise serializers.ValidationError("At least one seat must be selected")
        normalized = [str(seat).strip() for seat in value if str(seat).strip()]
        if not normalized:
            raise serializers.ValidationError("At least one valid seat must be selected")
        if len(set(normalized)) != len(normalized):
            raise serializers.ValidationError("Duplicate seat numbers are not allowed")
        return normalized


class PaymentSerializer(serializers.ModelSerializer):
    """Serializer for payment information"""

    booking = BookingSerializer(read_only=True)

    class Meta:
        model = Payment
        fields = (
            "id",
            "booking",
            "payment_method",
            "transaction_id",
            "amount",
            "payment_time",
            "is_successful",
            "gateway_response",
        )
        read_only_fields = ("id", "transaction_id", "payment_time", "is_successful")


class NotificationSerializer(serializers.ModelSerializer):
    """Serializer for notifications"""

    user_email = serializers.SerializerMethodField()
    user_name = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = (
            "id",
            "user_email",
            "user_name",
            "notification_type",
            "title",
            "message",
            "is_read",
            "email_sent",
            "created_at",
            "read_at",
        )
        read_only_fields = ("id", "email_sent", "created_at", "read_at")

    def get_user_email(self, obj):
        return obj.user.email if getattr(obj, "user_id", None) else None

    def get_user_name(self, obj):
        if not getattr(obj, "user_id", None):
            return None
        full_name = " ".join(filter(None, [obj.user.first_name, obj.user.last_name])).strip()
        return full_name or obj.user.username or obj.user.email


class SavedRouteSerializer(serializers.ModelSerializer):
    """Serializer for passenger-managed saved routes."""

    route_id = serializers.SerializerMethodField()

    class Meta:
        model = SavedRoute
        fields = (
            "id",
            "route_id",
            "source",
            "destination",
            "created_from_booking",
            "last_used_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_route_id(self, obj):
        return str(obj.route_id) if obj.route_id else None


class CreateSavedRouteSerializer(serializers.ModelSerializer):
    """Serializer for creating or updating saved routes."""

    route_id = serializers.UUIDField(required=False, allow_null=True, write_only=True)

    class Meta:
        model = SavedRoute
        fields = (
            "route_id",
            "source",
            "destination",
        )

    def validate(self, attrs):
        route_id = attrs.get("route_id")
        source = str(attrs.get("source") or "").strip().title()
        destination = str(attrs.get("destination") or "").strip().title()

        if route_id:
            try:
                route = Route.objects.get(id=route_id)
            except Route.DoesNotExist as exc:
                raise serializers.ValidationError({"route_id": "Invalid route selected"}) from exc
            attrs["resolved_route"] = route
            source = source or str(route.source or "").strip().title()
            destination = destination or str(route.destination or "").strip().title()

        if not source or not destination:
            raise serializers.ValidationError("Source and destination are required")
        if source.lower() == destination.lower():
            raise serializers.ValidationError(
                "Source and destination cannot be the same"
            )

        attrs["source"] = source
        attrs["destination"] = destination
        return attrs


class FavoriteBusSerializer(serializers.ModelSerializer):
    """Serializer for bus-level passenger favorites."""

    bus_id = serializers.SerializerMethodField()
    bus_number = serializers.SerializerMethodField()
    route = serializers.SerializerMethodField()

    class Meta:
        model = FavoriteBus
        fields = (
            "id",
            "bus_id",
            "bus_number",
            "route",
            "view_count",
            "last_viewed_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_bus_id(self, obj):
        return str(obj.bus_id) if obj.bus_id else None

    def get_bus_number(self, obj):
        return getattr(obj.bus, "bus_number", None)

    def get_route(self, obj):
        route = getattr(obj.bus, "route", None)
        if not route:
            return None
        return {
            "id": str(route.id),
            "source": route.source,
            "destination": route.destination,
        }


class CancellationSerializer(serializers.ModelSerializer):
    """Serializer for cancellation records."""

    class Meta:
        model = Cancellation
        fields = (
            "id",
            "cancellation_reference",
            "reason",
            "refund_amount",
            "cancellation_fee",
            "refund_percent",
            "refund_status",
            "cancelled_at",
            "updated_at",
        )
        read_only_fields = fields


class PricingRequestSerializer(serializers.Serializer):
    """Serializer for pricing requests"""

    schedule_id = serializers.UUIDField()
    user_id = serializers.UUIDField(required=False)

    def validate_schedule_id(self, value):
        try:
            BusSchedule.objects.get(id=value)
        except BusSchedule.DoesNotExist:
            raise serializers.ValidationError("Invalid schedule ID")
        return value


class PricingResponseSerializer(serializers.Serializer):
    """Serializer for pricing responses"""

    schedule_id = serializers.UUIDField()
    base_price = serializers.DecimalField(max_digits=10, decimal_places=2)
    predicted_price = serializers.DecimalField(max_digits=10, decimal_places=2, required=False)
    final_price = serializers.DecimalField(max_digits=10, decimal_places=2)
    demand_level = serializers.CharField()
    occupancy_rate = serializers.FloatField()
    seats_remaining = serializers.IntegerField()
    price_breakdown = serializers.DictField()
    confidence = serializers.FloatField(required=False)
    discounts = serializers.DictField(required=False)
    surge_info = serializers.DictField(required=False)
    price_trend = serializers.DictField(required=False)
    discount_applied = serializers.DictField(required=False)
    demand_forecast = serializers.DictField(required=False)
    multiplier = serializers.FloatField(required=False)
    reason = serializers.CharField(required=False)
    travel_event_type = serializers.CharField(required=False, allow_blank=True)
    travel_event_name = serializers.CharField(required=False, allow_blank=True)
    days_until_travel = serializers.IntegerField(required=False)
    days_to_event = serializers.IntegerField(required=False, allow_null=True)
    event_date = serializers.CharField(required=False, allow_blank=True)
    event_phase = serializers.CharField(required=False, allow_blank=True)
    warning_message = serializers.CharField(required=False, allow_blank=True)
    countdown_label = serializers.CharField(required=False, allow_blank=True)


class SearchRequestSerializer(serializers.Serializer):
    """Serializer for bus search requests"""

    source = serializers.CharField(max_length=100)
    destination = serializers.CharField(max_length=100)
    travel_date = serializers.DateField()
    passengers = serializers.IntegerField(min_value=1, max_value=10, default=1)

    def validate(self, attrs):
        source = attrs.get("source").lower().strip()
        destination = attrs.get("destination").lower().strip()

        if source == destination:
            raise serializers.ValidationError(
                "Source and destination cannot be the same"
            )

        return attrs


class FraudCheckRequestSerializer(serializers.Serializer):
    """Serializer for fraud check requests"""

    booking_data = serializers.DictField()
    user_id = serializers.UUIDField(required=False)
    ip_address = serializers.CharField(required=False, allow_blank=True)
    user_agent = serializers.CharField(required=False)


class FraudCheckResponseSerializer(serializers.Serializer):
    """Serializer for fraud check responses"""

    is_fraud = serializers.BooleanField()
    risk_score = serializers.FloatField()
    ml_prediction = serializers.DictField()
    rule_based_alerts = serializers.ListField()
    action_required = serializers.DictField()
    recommendations = serializers.ListField()
    analysis_timestamp = serializers.DateTimeField()


class SystemAnalyticsSerializer(serializers.ModelSerializer):
    """Serializer for system analytics"""

    class Meta:
        model = SystemAnalytics
        fields = (
            "date",
            "total_bookings",
            "total_revenue",
            "average_fare",
            "occupancy_rate",
            "fraud_attempts",
            "active_users",
            "ml_accuracy_score",
            "created_at",
        )
        read_only_fields = ("date", "created_at")


class PricingRuleSerializer(serializers.ModelSerializer):
    """Serializer for pricing rules."""

    class Meta:
        model = PricingRule
        fields = (
            "id",
            "rule_name",
            "min_days",
            "max_days",
            "multiplier",
            "is_active",
            "priority",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class PeakDaySerializer(serializers.ModelSerializer):
    """Serializer for peak day events."""

    class Meta:
        model = PeakDay
        fields = (
            "id",
            "date",
            "event_name",
            "type",
            "window_start",
            "window_end",
            "source",
            "multiplier_override",
            "metadata",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class CreatePricingRuleSerializer(serializers.ModelSerializer):
    """Serializer for creating pricing rules"""

    class Meta:
        model = PricingRule
        fields = (
            "rule_type",
            "rule_name",
            "conditions",
            "actions",
            "is_active",
            "priority",
        )


class AdminStatsSerializer(serializers.Serializer):
    """Serializer for admin statistics"""

    total_revenue = serializers.DecimalField(max_digits=15, decimal_places=2)
    total_bookings = serializers.IntegerField()
    avg_occupancy = serializers.FloatField()
    ml_accuracy = serializers.FloatField()
    fraud_alerts = serializers.IntegerField()
    active_users = serializers.IntegerField()
    peak_routes = serializers.ListField()
    demand_analytics = serializers.DictField()


class DemandAnalyticsSerializer(serializers.Serializer):
    """Serializer for demand analytics"""

    route_demand = serializers.DictField()
    seasonal_forecast = serializers.DictField()
    occupancy_heatmap = serializers.ListField()
    demand_trends = serializers.DictField()


class StopSerializer(serializers.ModelSerializer):
    """Serializer for stop records."""

    class Meta:
        model = Stop
        fields = (
            "id",
            "route",
            "bus",
            "name",
            "sequence_order",
            "expected_reaching_time",
            "actual_reaching_time",
            "status",
            "landmark",
            "latitude",
            "longitude",
            "distance_from_source",
            "is_pickup_point",
            "is_drop_point",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class StopManagementSerializer(serializers.Serializer):
    """Validation serializer for stop upserts."""

    id = serializers.UUIDField(required=False)
    name = serializers.CharField(max_length=150)
    sequence_order = serializers.IntegerField(min_value=1)
    expected_reaching_time = serializers.TimeField(required=False, allow_null=True)
    landmark = serializers.CharField(required=False, allow_blank=True)
    latitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, required=False, allow_null=True
    )
    longitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, required=False, allow_null=True
    )
    distance_from_source = serializers.DecimalField(
        max_digits=8, decimal_places=2, required=False, allow_null=True
    )
    is_pickup_point = serializers.BooleanField(required=False, default=True)
    is_drop_point = serializers.BooleanField(required=False, default=True)
    is_active = serializers.BooleanField(required=False, default=True)


class StopStatusUpdateSerializer(serializers.Serializer):
    """Validation serializer for stop status changes."""

    status = serializers.ChoiceField(choices=Stop.STATUS_CHOICES)
    actual_reaching_time = serializers.DateTimeField(required=False, allow_null=True)


class SeatSerializer(serializers.ModelSerializer):
    """Serializer for seat inventory."""

    class Meta:
        model = Seat
        fields = (
            "id",
            "bus",
            "seat_number",
            "seat_label",
            "seat_type",
            "deck",
            "row_number",
            "column_number",
            "is_window",
            "is_aisle",
            "is_pink_seat",
            "price_multiplier",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class SeatManagementSerializer(serializers.Serializer):
    """Validation serializer for seat management requests."""

    id = serializers.UUIDField(required=False)
    seat_number = serializers.CharField(max_length=10)
    seat_label = serializers.CharField(max_length=20, required=False, allow_blank=True)
    seat_type = serializers.ChoiceField(
        choices=Seat.SEAT_TYPES, required=False, default="standard"
    )
    deck = serializers.ChoiceField(
        choices=Seat.DECK_TYPES, required=False, default="single"
    )
    row_number = serializers.IntegerField(required=False, min_value=0, default=0)
    column_number = serializers.IntegerField(required=False, min_value=0, default=0)
    is_window = serializers.BooleanField(required=False, default=False)
    is_aisle = serializers.BooleanField(required=False, default=False)
    is_pink_seat = serializers.BooleanField(required=False, default=False)
    price_multiplier = serializers.DecimalField(
        max_digits=5, decimal_places=2, required=False, default="1.00"
    )
    is_active = serializers.BooleanField(required=False, default=True)

    def validate_seat_number(self, value):
        normalized = str(value).strip().upper()
        if not normalized:
            raise serializers.ValidationError("Seat number is required")
        return normalized


class MembershipSerializer(serializers.ModelSerializer):
    """Serializer for membership records."""

    class Meta:
        model = Membership
        fields = (
            "id",
            "plan_type",
            "monthly_price",
            "discount_percentage",
            "status",
            "started_at",
            "expires_at",
            "auto_renew",
            "benefits",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class MembershipPaymentSerializer(serializers.ModelSerializer):
    """Serializer for membership payment records."""

    class Meta:
        model = MembershipPayment
        fields = (
            "id",
            "plan_type",
            "payment_method",
            "transaction_id",
            "amount",
            "payment_time",
            "is_successful",
            "gateway_response",
        )
        read_only_fields = fields


class LoyaltyPointsSerializer(serializers.ModelSerializer):
    """Serializer for loyalty ledger history."""

    booking_reference = serializers.SerializerMethodField()
    membership_plan = serializers.SerializerMethodField()

    class Meta:
        model = LoyaltyPoints
        fields = (
            "id",
            "transaction_type",
            "points",
            "balance_after",
            "description",
            "booking_reference",
            "membership_plan",
            "created_at",
        )
        read_only_fields = fields

    def get_booking_reference(self, obj):
        return obj.booking.booking_reference if obj.booking else None

    def get_membership_plan(self, obj):
        return obj.membership.plan_type if obj.membership else None


class FraudAlertSerializer(serializers.ModelSerializer):
    """Serializer for fraud monitoring alerts."""

    user_email = serializers.SerializerMethodField()
    booking_reference = serializers.SerializerMethodField()
    resolved_by_email = serializers.SerializerMethodField()
    ip_address = serializers.CharField(read_only=True, allow_blank=True)

    class Meta:
        model = FraudAlert
        fields = (
            "id",
            "alert_type",
            "severity",
            "risk_score",
            "description",
            "ip_address",
            "user_agent",
            "is_resolved",
            "user_email",
            "booking_reference",
            "resolved_by_email",
            "resolution_notes",
            "created_at",
            "resolved_at",
        )
        read_only_fields = fields

    def get_user_email(self, obj):
        return obj.user.email if obj.user else None

    def get_booking_reference(self, obj):
        return obj.booking.booking_reference if obj.booking else None

    def get_resolved_by_email(self, obj):
        return obj.resolved_by.email if obj.resolved_by else None


class AdminUserManagementSerializer(serializers.ModelSerializer):
    """Serializer for admin-side user management views."""

    bookings_count = serializers.IntegerField(read_only=True)
    fraud_alert_count = serializers.IntegerField(read_only=True)
    membership_status = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "username",
            "first_name",
            "last_name",
            "phone",
            "role",
            "membership_type",
            "loyalty_points",
            "is_active",
            "is_verified",
            "is_staff",
            "date_joined",
            "last_login",
            "bookings_count",
            "fraud_alert_count",
            "membership_status",
        )
        read_only_fields = (
            "id",
            "email",
            "username",
            "loyalty_points",
            "is_staff",
            "date_joined",
            "last_login",
            "bookings_count",
            "fraud_alert_count",
            "membership_status",
        )

    def get_membership_status(self, obj):
        membership = getattr(obj, "membership", None)
        return membership.status if membership else None


class AdminUserUpdateSerializer(serializers.ModelSerializer):
    """Serializer for admin user updates."""

    class Meta:
        model = User
        fields = (
            "first_name",
            "last_name",
            "phone",
            "role",
            "membership_type",
            "is_active",
            "is_verified",
        )
