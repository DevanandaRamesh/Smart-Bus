from decimal import Decimal
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from .models import (
    Booking,
    Bus,
    BusAgency,
    BusSchedule,
    Cancellation,
    LoyaltyPoints,
    Membership,
    Route,
    Seat,
    Stop,
    User,
)


class CoreModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="traveler",
            email="traveler@example.com",
            password="pass12345",
        )
        self.owner = User.objects.create_user(
            username="operator",
            email="operator@example.com",
            password="pass12345",
            role="bus_owner",
        )
        self.agency = BusAgency.objects.create(
            name="City Line",
            owner=self.owner,
            contact_email="agency@example.com",
            contact_phone="9999999999",
            address="Main Road",
        )
        self.route = Route.objects.create(
            source="Chennai",
            destination="Bengaluru",
            agency=self.agency,
            distance=Decimal("350.00"),
            duration=Decimal("7.50"),
            base_fare=Decimal("799.00"),
            stops=["Vellore", "Krishnagiri"],
        )
        self.bus = Bus.objects.create(
            agency=self.agency,
            route=self.route,
            bus_number="TN01AB1234",
            bus_type="ac_seater",
            total_seats=40,
            comfort_level=4,
            amenities=["wifi", "charging"],
        )
        self.schedule = BusSchedule.objects.create(
            bus=self.bus,
            departure_time=timezone.now() + timedelta(days=2),
            arrival_time=timezone.now() + timedelta(days=2, hours=8),
            available_seats=40,
            base_price=Decimal("799.00"),
        )

    def test_user_creation_creates_membership_record(self):
        membership = Membership.objects.get(user=self.user)
        self.assertEqual(membership.plan_type, self.user.membership_type)
        self.assertEqual(membership.status, "active")

    def test_operator_profile_links_to_owned_agency(self):
        operator_profile = self.owner.operator_profile
        self.assertTrue(operator_profile.agencies.filter(id=self.agency.id).exists())

    def test_stop_and_seat_models_attach_to_route_and_bus(self):
        stop = Stop.objects.create(
            route=self.route,
            bus=self.bus,
            name="Vellore",
            sequence_order=1,
            status="scheduled",
        )
        seat = Seat.objects.create(bus=self.bus, seat_number="1", seat_label="1")

        self.assertEqual(self.route.stop_points.get(id=stop.id), stop)
        self.assertEqual(self.bus.seat_map.get(id=seat.id), seat)

    def test_booking_supports_pricing_context_and_loyalty_records(self):
        booking = Booking.objects.create(
            user=self.user,
            schedule=self.schedule,
            booking_reference="BOOK123456",
            passenger_name="Test Traveler",
            passenger_email="traveler@example.com",
            passenger_phone="9999999999",
            seat_numbers=["1"],
            base_fare=Decimal("799.00"),
            dynamic_price=Decimal("899.00"),
            discount_amount=Decimal("50.00"),
            final_price=Decimal("849.00"),
            pricing_context={"demand_level": "High"},
            loyalty_points_earned=8,
            booking_status="confirmed",
        )

        self.assertEqual(booking.pricing_context["demand_level"], "High")
        self.assertTrue(LoyaltyPoints.objects.filter(booking=booking).exists())

    def test_cancellation_model_tracks_refund_details(self):
        booking = Booking.objects.create(
            user=self.user,
            schedule=self.schedule,
            booking_reference="BOOK654321",
            passenger_name="Cancel Traveler",
            passenger_email="traveler@example.com",
            passenger_phone="9999999999",
            seat_numbers=["2"],
            base_fare=Decimal("799.00"),
            dynamic_price=Decimal("849.00"),
            discount_amount=Decimal("0.00"),
            final_price=Decimal("849.00"),
            booking_status="cancelled",
            payment_status="refunded",
        )
        cancellation = Cancellation.objects.create(
            booking=booking,
            cancelled_by=self.user,
            refund_amount=Decimal("424.50"),
            cancellation_fee=Decimal("424.50"),
            refund_percent=Decimal("50.00"),
            refund_status="processed",
        )

        self.assertEqual(booking.cancellation_record, cancellation)
        self.assertEqual(cancellation.refund_status, "processed")
