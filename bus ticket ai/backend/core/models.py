import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class User(AbstractUser):
    """Extended user model for the bus ticket system."""

    MEMBERSHIP_TYPES = [
        ("regular", "Regular"),
        ("silver", "Silver"),
        ("gold", "Gold"),
        ("platinum", "Platinum"),
    ]

    GENDER_CHOICES = [
        ("male", "Male"),
        ("female", "Female"),
        ("other", "Other"),
        ("prefer_not_to_say", "Prefer not to say"),
    ]

    ROLE_CHOICES = [
        ("user", "User"),
        ("bus_owner", "Bus Owner"),
        ("admin", "Admin"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone = models.CharField(max_length=20, blank=True, null=True)
    gender = models.CharField(
        max_length=20,
        choices=GENDER_CHOICES,
        null=True,
        blank=True,
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="user")
    membership_type = models.CharField(
        max_length=20,
        choices=MEMBERSHIP_TYPES,
        default="regular",
    )
    loyalty_points = models.IntegerField(default=0)
    is_verified = models.BooleanField(default=False)
    date_of_birth = models.DateField(blank=True, null=True)
    profile_picture = models.ImageField(
        upload_to="profile_pics/",
        blank=True,
        null=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "users"
        verbose_name = "User"
        verbose_name_plural = "Users"

    def __str__(self):
        return f"{self.email} ({self.membership_type})"

    @property
    def membership_discount(self):
        """Return the discount tied to the user's current plan."""
        discounts = {"regular": 0, "silver": 5, "gold": 10, "platinum": 15}
        return discounts.get(self.membership_type, 0)


class BusOperator(models.Model):
    """Profile model for users who manage bus operations."""

    VERIFICATION_STATUSES = [
        ("pending", "Pending"),
        ("verified", "Verified"),
        ("rejected", "Rejected"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="operator_profile",
    )
    agencies = models.ManyToManyField(
        "BusAgency",
        blank=True,
        related_name="operator_profiles",
    )
    business_name = models.CharField(max_length=150, blank=True)
    support_email = models.EmailField(blank=True)
    support_phone = models.CharField(max_length=20, blank=True)
    office_address = models.TextField(blank=True)
    license_number = models.CharField(max_length=100, blank=True)
    verification_status = models.CharField(
        max_length=20,
        choices=VERIFICATION_STATUSES,
        default="pending",
    )
    is_active = models.BooleanField(default=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "bus_operators"
        verbose_name = "Bus Operator"
        verbose_name_plural = "Bus Operators"

    def __str__(self):
        return self.business_name or self.user.get_username()


class BusAgency(models.Model):
    """Bus agency model."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True)
    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="agencies",
        null=True,
        blank=True,
    )
    contact_email = models.EmailField()
    contact_phone = models.CharField(max_length=20)
    address = models.TextField()
    is_active = models.BooleanField(default=True)
    rating = models.DecimalField(max_digits=3, decimal_places=2, default=4.0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "bus_agencies"
        verbose_name = "Bus Agency"
        verbose_name_plural = "Bus Agencies"

    def __str__(self):
        return self.name


class Route(models.Model):
    """Bus route model."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source = models.CharField(max_length=100)
    destination = models.CharField(max_length=100)
    agency = models.ForeignKey(
        BusAgency,
        on_delete=models.CASCADE,
        related_name="routes",
        null=True,
        blank=True,
    )
    distance = models.DecimalField(max_digits=8, decimal_places=2)
    duration = models.DecimalField(max_digits=5, decimal_places=2)
    base_fare = models.DecimalField(max_digits=10, decimal_places=2)
    frequency = models.CharField(max_length=50, default="Daily")
    departure_time = models.TimeField(null=True, blank=True)
    arrival_time = models.TimeField(null=True, blank=True)
    stops = models.JSONField(default=list, blank=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "routes"
        verbose_name = "Route"
        verbose_name_plural = "Routes"
        unique_together = ["agency", "source", "destination"]

    def __str__(self):
        return f"{self.source} to {self.destination}"

    def save(self, *args, **kwargs):
        if self.source:
            self.source = self.source.title()
        if self.destination:
            self.destination = self.destination.title()
        super().save(*args, **kwargs)


class SavedRoute(models.Model):
    """Passenger-managed saved routes for quick rebooking."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="saved_routes",
    )
    route = models.ForeignKey(
        Route,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="saved_by_users",
    )
    source = models.CharField(max_length=100)
    destination = models.CharField(max_length=100)
    created_from_booking = models.BooleanField(default=False)
    last_used_at = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "saved_routes"
        verbose_name = "Saved Route"
        verbose_name_plural = "Saved Routes"
        unique_together = ["user", "source", "destination"]
        ordering = ["-last_used_at", "source", "destination"]

    def __str__(self):
        return f"{self.user.email}: {self.source} to {self.destination}"

    def save(self, *args, **kwargs):
        if self.source:
            self.source = self.source.title()
        if self.destination:
            self.destination = self.destination.title()
        super().save(*args, **kwargs)


class FavoriteBus(models.Model):
    """Tracks buses a passenger frequently views."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="favorite_buses",
    )
    bus = models.ForeignKey(
        "Bus",
        on_delete=models.CASCADE,
        related_name="favorited_by_users",
    )
    view_count = models.PositiveIntegerField(default=0)
    last_viewed_at = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "favorite_buses"
        verbose_name = "Favorite Bus"
        verbose_name_plural = "Favorite Buses"
        unique_together = ["user", "bus"]
        ordering = ["-view_count", "-last_viewed_at"]

    def __str__(self):
        return f"{self.user.email}: {self.bus.bus_number}"


class Bus(models.Model):
    """Bus model."""

    BUS_TYPES = [
        ("non_ac_seater", "Non-AC Seater"),
        ("ac_seater", "AC Seater"),
        ("non_ac_sleeper", "Non-AC Sleeper"),
        ("ac_sleeper", "AC Sleeper"),
        ("volvo", "Volvo"),
        ("luxury", "Luxury"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    agency = models.ForeignKey(
        BusAgency,
        on_delete=models.CASCADE,
        related_name="buses",
    )
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="buses")
    bus_number = models.CharField(max_length=20)
    bus_type = models.CharField(max_length=20, choices=BUS_TYPES)
    total_seats = models.IntegerField()
    per_person_charge = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )
    comfort_level = models.IntegerField(default=1)
    amenities = models.JSONField(default=list)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "buses"
        verbose_name = "Bus"
        verbose_name_plural = "Buses"

    def __str__(self):
        return f"{self.bus_number} - {self.route}"


class Stop(models.Model):
    """Normalized stop model for route and bus level stop definitions."""

    STATUS_CHOICES = [
        ("scheduled", "Scheduled"),
        ("reached", "Reached"),
        ("delayed", "Delayed"),
        ("skipped", "Skipped"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="stop_points")
    bus = models.ForeignKey(
        Bus,
        on_delete=models.CASCADE,
        related_name="stops",
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=150)
    sequence_order = models.PositiveIntegerField()
    expected_reaching_time = models.TimeField(null=True, blank=True)
    actual_reaching_time = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="scheduled",
    )
    landmark = models.CharField(max_length=255, blank=True)
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
    )
    distance_from_source = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
    )
    is_pickup_point = models.BooleanField(default=True)
    is_drop_point = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "stops"
        verbose_name = "Stop"
        verbose_name_plural = "Stops"
        ordering = ["route", "sequence_order", "name"]

    def __str__(self):
        return f"{self.route}: {self.name}"


class Seat(models.Model):
    """Normalized seat master for each bus."""

    SEAT_TYPES = [
        ("standard", "Standard"),
        ("premium", "Premium"),
        ("sleeper", "Sleeper"),
        ("ladies_only", "Ladies Only"),
    ]

    DECK_TYPES = [
        ("single", "Single Deck"),
        ("lower", "Lower Deck"),
        ("upper", "Upper Deck"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    bus = models.ForeignKey(Bus, on_delete=models.CASCADE, related_name="seat_map")
    seat_number = models.CharField(max_length=10)
    seat_label = models.CharField(max_length=20, blank=True)
    seat_type = models.CharField(
        max_length=20,
        choices=SEAT_TYPES,
        default="standard",
    )
    deck = models.CharField(max_length=20, choices=DECK_TYPES, default="single")
    row_number = models.PositiveIntegerField(default=0)
    column_number = models.PositiveIntegerField(default=0)
    is_window = models.BooleanField(default=False)
    is_aisle = models.BooleanField(default=False)
    is_pink_seat = models.BooleanField(default=False)
    price_multiplier = models.DecimalField(max_digits=5, decimal_places=2, default=1.00)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "seats"
        verbose_name = "Seat"
        verbose_name_plural = "Seats"
        unique_together = ["bus", "seat_number"]
        ordering = ["bus", "row_number", "column_number", "seat_number"]

    def __str__(self):
        return f"{self.bus.bus_number} - Seat {self.seat_number}"


class BusSchedule(models.Model):
    """Bus schedule model."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    bus = models.ForeignKey(Bus, on_delete=models.CASCADE, related_name="schedules")
    departure_time = models.DateTimeField()
    arrival_time = models.DateTimeField()
    available_seats = models.IntegerField()
    base_price = models.DecimalField(max_digits=10, decimal_places=2)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "bus_schedules"
        verbose_name = "Bus Schedule"
        verbose_name_plural = "Bus Schedules"

    def __str__(self):
        return f"{self.bus.bus_number} - {self.departure_time}"

    @property
    def occupancy_rate(self):
        if self.bus.total_seats == 0:
            return 0
        booked_seats = self.bus.total_seats - self.available_seats
        return (booked_seats / self.bus.total_seats) * 100

    @property
    def seats_remaining(self):
        return self.available_seats


class Membership(models.Model):
    """Persistent membership record for each user."""

    STATUS_CHOICES = [
        ("active", "Active"),
        ("expired", "Expired"),
        ("cancelled", "Cancelled"),
        ("paused", "Paused"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="membership")
    plan_type = models.CharField(
        max_length=20,
        choices=User.MEMBERSHIP_TYPES,
        default="regular",
    )
    monthly_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    discount_percentage = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active")
    started_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField(null=True, blank=True)
    auto_renew = models.BooleanField(default=False)
    benefits = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "memberships"
        verbose_name = "Membership"
        verbose_name_plural = "Memberships"

    def __str__(self):
        return f"{self.user.email} - {self.plan_type}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.user.membership_type != self.plan_type:
            User.objects.filter(pk=self.user_id).update(membership_type=self.plan_type)


class Booking(models.Model):
    """Booking model."""

    BOOKING_STATUS = [
        ("pending", "Pending"),
        ("confirmed", "Confirmed"),
        ("cancelled", "Cancelled"),
        ("completed", "Completed"),
    ]

    PAYMENT_STATUS = [
        ("pending", "Pending"),
        ("paid", "Paid"),
        ("failed", "Failed"),
        ("refunded", "Refunded"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="bookings")
    schedule = models.ForeignKey(
        BusSchedule,
        on_delete=models.CASCADE,
        related_name="bookings",
    )
    booking_reference = models.CharField(max_length=20, unique=True)
    passenger_name = models.CharField(max_length=100)
    passenger_email = models.EmailField()
    passenger_phone = models.CharField(max_length=20)
    seat_numbers = models.JSONField(default=list)
    base_fare = models.DecimalField(max_digits=10, decimal_places=2)
    dynamic_price = models.DecimalField(max_digits=10, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    final_price = models.DecimalField(max_digits=10, decimal_places=2)
    pricing_context = models.JSONField(default=dict, blank=True)
    booking_status = models.CharField(
        max_length=20,
        choices=BOOKING_STATUS,
        default="pending",
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS,
        default="pending",
    )
    loyalty_points_earned = models.IntegerField(default=0)
    booking_time = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "bookings"
        verbose_name = "Booking"
        verbose_name_plural = "Bookings"

    def __str__(self):
        return f"{self.booking_reference} - {self.passenger_name}"

    @property
    def total_discount(self):
        if self.base_fare == 0:
            return 0
        return (self.discount_amount / self.base_fare) * 100


class Payment(models.Model):
    """Payment model."""

    PAYMENT_METHODS = [
        ("credit_card", "Credit Card"),
        ("debit_card", "Debit Card"),
        ("net_banking", "Net Banking"),
        ("upi", "UPI"),
        ("wallet", "Wallet"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    booking = models.OneToOneField(
        Booking,
        on_delete=models.CASCADE,
        related_name="payment",
    )
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS)
    transaction_id = models.CharField(max_length=100, unique=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_time = models.DateTimeField(auto_now_add=True)
    is_successful = models.BooleanField(default=False)
    gateway_response = models.JSONField(default=dict)

    class Meta:
        db_table = "payments"
        verbose_name = "Payment"
        verbose_name_plural = "Payments"

    def __str__(self):
        return f"{self.transaction_id} - {self.booking.booking_reference}"


class MembershipPayment(models.Model):
    """Payment record for activating paid membership plans."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="membership_payments",
    )
    membership = models.ForeignKey(
        Membership,
        on_delete=models.CASCADE,
        related_name="payments",
    )
    plan_type = models.CharField(max_length=20, choices=User.MEMBERSHIP_TYPES)
    payment_method = models.CharField(max_length=20, choices=Payment.PAYMENT_METHODS)
    transaction_id = models.CharField(max_length=100, unique=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_time = models.DateTimeField(auto_now_add=True)
    is_successful = models.BooleanField(default=False)
    gateway_response = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "membership_payments"
        verbose_name = "Membership Payment"
        verbose_name_plural = "Membership Payments"

    def __str__(self):
        return f"{self.transaction_id} - {self.user.email} - {self.plan_type}"


class Cancellation(models.Model):
    """Cancellation and refund audit trail for a booking."""

    REFUND_STATUSES = [
        ("initiated", "Initiated"),
        ("processed", "Processed"),
        ("failed", "Failed"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    booking = models.OneToOneField(
        Booking,
        on_delete=models.CASCADE,
        related_name="cancellation_record",
    )
    cancellation_reference = models.CharField(
        max_length=24,
        unique=True,
        blank=True,
    )
    cancelled_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="processed_cancellations",
    )
    reason = models.TextField(blank=True)
    refund_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    cancellation_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    refund_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    refund_status = models.CharField(
        max_length=20,
        choices=REFUND_STATUSES,
        default="initiated",
    )
    notes = models.TextField(blank=True)
    cancelled_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "cancellations"
        verbose_name = "Cancellation"
        verbose_name_plural = "Cancellations"

    def __str__(self):
        return f"{self.booking.booking_reference} cancellation"

    def save(self, *args, **kwargs):
        if not self.cancellation_reference:
            self.cancellation_reference = f"CAN{uuid.uuid4().hex[:12].upper()}"
        super().save(*args, **kwargs)


class LoyaltyPoints(models.Model):
    """Ledger table for loyalty point activity."""

    TRANSACTION_TYPES = [
        ("earned", "Earned"),
        ("redeemed", "Redeemed"),
        ("adjusted", "Adjusted"),
        ("expired", "Expired"),
        ("reversed", "Reversed"),
        ("bonus", "Bonus"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="loyalty_transactions",
    )
    booking = models.ForeignKey(
        Booking,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="loyalty_transactions",
    )
    membership = models.ForeignKey(
        Membership,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="loyalty_transactions",
    )
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES)
    points = models.IntegerField()
    balance_after = models.IntegerField(default=0)
    description = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "loyalty_points"
        verbose_name = "Loyalty Points"
        verbose_name_plural = "Loyalty Points"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.email} - {self.transaction_type} ({self.points})"


class FraudAlert(models.Model):
    """Fraud alert model."""

    ALERT_TYPES = [
        ("suspicious_pattern", "Suspicious Pattern"),
        ("bulk_booking", "Bulk Booking"),
        ("price_anomaly", "Price Anomaly"),
        ("ip_mismatch", "IP Mismatch"),
        ("multiple_accounts", "Multiple Accounts"),
    ]

    SEVERITY_LEVELS = [
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("critical", "Critical"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="fraud_alerts",
        null=True,
        blank=True,
    )
    booking = models.ForeignKey(
        Booking,
        on_delete=models.CASCADE,
        related_name="fraud_alerts",
        null=True,
        blank=True,
    )
    alert_type = models.CharField(max_length=30, choices=ALERT_TYPES)
    severity = models.CharField(max_length=20, choices=SEVERITY_LEVELS)
    risk_score = models.DecimalField(max_digits=5, decimal_places=2)
    description = models.TextField()
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    is_resolved = models.BooleanField(default=False)
    resolved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_fraud_alerts",
    )
    resolution_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "fraud_alerts"
        verbose_name = "Fraud Alert"
        verbose_name_plural = "Fraud Alerts"

    def __str__(self):
        return f"{self.alert_type} - {self.severity}"


class Notification(models.Model):
    """Notification model."""

    NOTIFICATION_TYPES = [
        ("booking_confirmation", "Booking Confirmation"),
        ("booking_cancellation", "Booking Cancellation"),
        ("payment_success", "Payment Success"),
        ("price_drop", "Price Drop"),
        ("high_demand", "High Demand"),
        ("location_reminder", "Location Reminder"),
        ("loyalty_reward", "Loyalty Reward"),
        ("membership_update", "Membership Update"),
        ("trip_update", "Trip Update"),
        ("system_update", "System Update"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    notification_type = models.CharField(max_length=30, choices=NOTIFICATION_TYPES)
    title = models.CharField(max_length=200)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    email_sent = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "notifications"
        verbose_name = "Notification"
        verbose_name_plural = "Notifications"

    def __str__(self):
        return f"{self.title} - {self.user.email}"


class SystemAnalytics(models.Model):
    """System analytics model."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    date = models.DateField()
    total_bookings = models.IntegerField(default=0)
    total_revenue = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    average_fare = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    occupancy_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    fraud_attempts = models.IntegerField(default=0)
    active_users = models.IntegerField(default=0)
    ml_accuracy_score = models.DecimalField(max_digits=5, decimal_places=4, default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "system_analytics"
        verbose_name = "System Analytics"
        verbose_name_plural = "System Analytics"
        unique_together = ["date"]

    def __str__(self):
        return f"Analytics for {self.date}"


class WomenSafetyAlert(models.Model):
    """Women's safety alert model."""

    ALERT_TYPES = [
        ("emergency", "Emergency"),
        ("harassment", "Harassment"),
        ("suspicious_activity", "Suspicious Activity"),
        ("route_deviation", "Route Deviation"),
        ("unauthorized_stop", "Unauthorized Stop"),
    ]

    SEVERITY_LEVELS = [
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("critical", "Critical"),
    ]

    STATUS_CHOICES = [
        ("active", "Active"),
        ("resolved", "Resolved"),
        ("false_alarm", "False Alarm"),
        ("investigating", "Investigating"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="safety_alerts",
    )
    booking = models.ForeignKey(
        Booking,
        on_delete=models.CASCADE,
        related_name="safety_alerts",
        null=True,
        blank=True,
    )
    alert_type = models.CharField(max_length=30, choices=ALERT_TYPES)
    severity = models.CharField(max_length=20, choices=SEVERITY_LEVELS)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active")
    description = models.TextField()
    current_location = models.JSONField(default=dict)
    bus_location = models.JSONField(default=dict)
    contact_number = models.CharField(max_length=20, blank=True)
    emergency_contacts = models.JSONField(default=list)
    is_anonymous = models.BooleanField(default=False)
    resolved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_safety_alerts",
    )
    resolution_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "women_safety_alerts"
        verbose_name = "Women's Safety Alert"
        verbose_name_plural = "Women's Safety Alerts"

    def __str__(self):
        return f"{self.alert_type} - {self.user.email}"


class WomenSafetyResource(models.Model):
    """Women's safety resources and helplines."""

    RESOURCE_TYPES = [
        ("helpline", "Helpline"),
        ("police", "Police"),
        ("hospital", "Hospital"),
        ("ngo", "NGO"),
        ("legal_aid", "Legal Aid"),
        ("counseling", "Counseling"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    resource_type = models.CharField(max_length=20, choices=RESOURCE_TYPES)
    name = models.CharField(max_length=200)
    description = models.TextField()
    contact_number = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    website = models.URLField(blank=True)
    address = models.TextField(blank=True)
    is_24_7 = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    priority = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "women_safety_resources"
        verbose_name = "Women's Safety Resource"
        verbose_name_plural = "Women's Safety Resources"

    def __str__(self):
        return self.name


class PeakDay(models.Model):
    """Event-based peak days that trigger dynamic pricing."""

    PEAK_TYPES = [
        ("peak", "Peak Day"),
        ("holiday", "Public Holiday"),
        ("festival", "Festival"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    date = models.DateField(unique=True)
    event_name = models.CharField(max_length=150)
    type = models.CharField(max_length=20, choices=PEAK_TYPES, default="peak")
    window_start = models.DateField(null=True, blank=True)
    window_end = models.DateField(null=True, blank=True)
    source = models.CharField(max_length=50, default="calendar")
    multiplier_override = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Optional multiplier to override default rules for this specific day.",
    )
    metadata = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "peak_days"
        verbose_name = "Peak Day"
        verbose_name_plural = "Peak Days"
        ordering = ["date"]

    def __str__(self):
        return f"{self.date} - {self.event_name}"


class PricingRule(models.Model):
    """Dynamic pricing rules based on proximity to peak days."""
    """Pricing rules model."""

    RULE_TYPES = [
        ("surge_multiplier", "Surge Multiplier"),
        ("discount_threshold", "Discount Threshold"),
        ("weekend_multiplier", "Weekend Multiplier"),
        ("peak_season_multiplier", "Peak Season Multiplier"),
        ("loyalty_discount", "Loyalty Discount"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    rule_name = models.CharField(max_length=100)
    min_days = models.IntegerField(default=0)
    max_days = models.IntegerField(default=0)
    multiplier = models.DecimalField(max_digits=5, decimal_places=2, default=1.0)
    is_active = models.BooleanField(default=True)
    priority = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "pricing_rules"
        verbose_name = "Pricing Rule"
        verbose_name_plural = "Pricing Rules"

    def __str__(self):
        return self.rule_name


class DynamicPricingSnapshot(models.Model):
    """Daily persisted dynamic pricing snapshot for each active schedule."""

    EVENT_PHASE_CHOICES = [
        ("normal", "Normal"),
        ("pre_event", "Pre Event"),
        ("event_day", "Event Day"),
        ("post_event", "Post Event"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    schedule = models.ForeignKey(
        BusSchedule,
        on_delete=models.CASCADE,
        related_name="pricing_snapshots",
    )
    route = models.ForeignKey(
        Route,
        on_delete=models.CASCADE,
        related_name="pricing_snapshots",
    )
    peak_day = models.ForeignKey(
        PeakDay,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pricing_snapshots",
    )
    snapshot_date = models.DateField(default=timezone.localdate)
    travel_date = models.DateField()
    event_date = models.DateField(null=True, blank=True)
    event_name = models.CharField(max_length=150, blank=True)
    event_type = models.CharField(max_length=30, blank=True)
    event_phase = models.CharField(
        max_length=20,
        choices=EVENT_PHASE_CHOICES,
        default="normal",
    )
    days_to_event = models.IntegerField(null=True, blank=True)
    base_price = models.DecimalField(max_digits=10, decimal_places=2)
    dynamic_price = models.DecimalField(max_digits=10, decimal_places=2)
    adjustment_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    adjustment_ratio = models.DecimalField(max_digits=6, decimal_places=4, default=0)
    demand_level = models.CharField(max_length=30, blank=True)
    seat_availability_ratio = models.DecimalField(max_digits=6, decimal_places=4, default=0)
    route_popularity_multiplier = models.DecimalField(max_digits=6, decimal_places=4, default=0)
    warning_message = models.CharField(max_length=255, blank=True)
    countdown_label = models.CharField(max_length=120, blank=True)
    pricing_metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "dynamic_pricing_snapshots"
        verbose_name = "Dynamic Pricing Snapshot"
        verbose_name_plural = "Dynamic Pricing Snapshots"
        ordering = ["-snapshot_date", "travel_date", "schedule__departure_time"]
        unique_together = ["schedule", "snapshot_date"]

    def __str__(self):
        return f"{self.schedule_id} @ {self.snapshot_date}"
