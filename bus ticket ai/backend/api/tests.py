from decimal import Decimal
from datetime import date, datetime, timedelta
from unittest.mock import patch

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from core.models import (
    Booking,
    Bus,
    BusAgency,
    BusSchedule,
    FavoriteBus,
    FraudAlert,
    LoyaltyPoints,
    Membership,
    MembershipPayment,
    Notification,
    Payment,
    Route,
    SavedRoute,
    Seat,
    Stop,
    User,
)
from services.pricing_service import DynamicPricingService
from services.ml_service import MLModelLoader


class BaseApiTestCase(APITestCase):
    def create_user(self, username, email, role="user", **extra_fields):
        user = User.objects.create_user(
            username=username,
            email=email,
            password="pass12345",
            role=role,
            **extra_fields,
        )
        if role == "admin":
            user.is_staff = True
            user.save(update_fields=["is_staff"])
        return user


class AuthApiTests(BaseApiTestCase):
    def test_login_and_register_pages_render_successfully(self):
        login_response = self.client.get(reverse("login_page"))
        register_response = self.client.get(reverse("register_page"))

        self.assertEqual(login_response.status_code, status.HTTP_200_OK)
        self.assertContains(login_response, 'id="loginForm"')
        self.assertContains(login_response, "Bus Owner")
        self.assertEqual(register_response.status_code, status.HTTP_200_OK)
        self.assertContains(register_response, 'id="registerForm"')
        self.assertContains(register_response, "Bus Owner Login")

    def test_authenticated_user_is_redirected_away_from_auth_pages(self):
        passenger = self.create_user("auth-passenger", "auth-passenger@example.com")
        self.client.force_login(passenger)

        login_response = self.client.get(reverse("login_page"))
        register_response = self.client.get(reverse("register_page"))

        self.assertEqual(login_response.status_code, status.HTTP_302_FOUND)
        self.assertEqual(login_response["Location"], reverse("dashboard_page"))
        self.assertEqual(register_response.status_code, status.HTTP_302_FOUND)
        self.assertEqual(register_response["Location"], reverse("dashboard_page"))

    def test_authenticated_user_auth_page_redirect_respects_safe_redirect_param(self):
        owner = self.create_user("auth-owner", "auth-owner@example.com", role="bus_owner")
        self.client.force_login(owner)

        response = self.client.get(f"{reverse('login_page')}?redirect=/owner/bookings/")

        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        self.assertEqual(response["Location"], "/owner/bookings/")

    def test_user_can_register_with_email_as_username(self):
        response = self.client.post(
            reverse("register"),
            {
                "email": "newuser@example.com",
                "password": "StrongPass123!",
                "password_confirm": "StrongPass123!",
                "first_name": "New",
                "last_name": "User",
                "phone": "9876543210",
                "role": "user",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email="newuser@example.com")
        self.assertEqual(user.username, "newuser@example.com")
        self.assertEqual(user.role, "user")
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_bus_owner_registration_creates_agency(self):
        response = self.client.post(
            reverse("register"),
            {
                "email": "owner-auth@example.com",
                "password": "StrongPass123!",
                "password_confirm": "StrongPass123!",
                "first_name": "Owner",
                "last_name": "Operator",
                "phone": "9123456789",
                "role": "bus_owner",
                "company_name": "Auth Travels",
                "state": "Tamil Nadu",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email="owner-auth@example.com")
        agency = BusAgency.objects.get(owner=user)
        self.assertEqual(agency.name, "Auth Travels")
        self.assertEqual(agency.address, "Tamil Nadu")

    def test_registration_rejects_duplicate_email_and_public_admin_role(self):
        self.create_user("existing-user", "existing@example.com")

        duplicate_response = self.client.post(
            reverse("register"),
            {
                "email": "existing@example.com",
                "password": "StrongPass123!",
                "password_confirm": "StrongPass123!",
                "first_name": "Existing",
                "last_name": "User",
                "phone": "9988776655",
                "role": "user",
            },
            format="json",
        )
        self.assertEqual(duplicate_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", duplicate_response.data)

        admin_response = self.client.post(
            reverse("register"),
            {
                "email": "public-admin@example.com",
                "password": "StrongPass123!",
                "password_confirm": "StrongPass123!",
                "first_name": "Public",
                "last_name": "Admin",
                "phone": "9988776644",
                "role": "admin",
            },
            format="json",
        )
        self.assertEqual(admin_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("role", admin_response.data)

    def test_user_can_login_with_case_insensitive_email(self):
        self.create_user("login-user", "LoginUser@example.com")

        response = self.client.post(
            reverse("login"),
            {
                "email": "loginuser@example.com",
                "password": "pass12345",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["user"]["email"], "LoginUser@example.com")
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)


class PassengerApiTests(BaseApiTestCase):
    def setUp(self):
        self.user = self.create_user("passenger", "passenger@example.com")
        self.agency = BusAgency.objects.create(
            name="Passenger Agency",
            owner=self.create_user("owner-passenger", "owner-passenger@example.com", role="bus_owner"),
            contact_email="agency@example.com",
            contact_phone="9999999999",
            address="Test Address",
        )
        self.route = Route.objects.create(
            source="Chennai",
            destination="Madurai",
            agency=self.agency,
            distance=Decimal("462.00"),
            duration=Decimal("8.00"),
            base_fare=Decimal("650.00"),
        )
        self.bus = Bus.objects.create(
            agency=self.agency,
            route=self.route,
            bus_number="TN-01-PA-1001",
            bus_type="ac_seater",
            total_seats=40,
            amenities=["WiFi", "Water"],
        )
        self.schedule = BusSchedule.objects.create(
            bus=self.bus,
            departure_time=timezone.now() + timedelta(days=2),
            arrival_time=timezone.now() + timedelta(days=2, hours=8),
            available_seats=38,
            base_price=Decimal("650.00"),
        )
        self.booking = Booking.objects.create(
            user=self.user,
            schedule=self.schedule,
            booking_reference="PASSBOOK1234567890",
            passenger_name="Passenger User",
            passenger_email=self.user.email,
            passenger_phone="9000000001",
            seat_numbers=["1A", "1B"],
            base_fare=Decimal("650.00"),
            dynamic_price=Decimal("640.00"),
            final_price=Decimal("620.00"),
            booking_status="confirmed",
            payment_status="paid",
            loyalty_points_earned=6,
            pricing_context={"final_price": 620.0},
        )
        Membership.objects.update_or_create(
            user=self.user,
            defaults={
                "plan_type": "silver",
                "monthly_price": Decimal("149.00"),
                "discount_percentage": 5,
                "status": "active",
            },
        )
        self.user.membership_type = "silver"
        self.user.loyalty_points = 12
        self.user.save(update_fields=["membership_type", "loyalty_points"])
        LoyaltyPoints.objects.create(
            user=self.user,
            booking=self.booking,
            membership=self.user.membership,
            transaction_type="earned",
            points=6,
            balance_after=12,
            description="Trip points earned",
        )

    def test_public_featured_search_returns_upcoming_buses(self):
        response = self.client.get("/api/search/featured/?limit=3")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("featured_buses", response.data)
        self.assertGreaterEqual(len(response.data["featured_buses"]), 1)
        featured_bus = response.data["featured_buses"][0]
        self.assertEqual(featured_bus["bus"]["route"]["source"], "Chennai")
        self.assertEqual(featured_bus["bus"]["route"]["destination"], "Madurai")
        self.assertIn("current_price", featured_bus)

    def test_public_search_generates_missing_schedule_for_active_bus(self):
        route = Route.objects.create(
            source="Kochi",
            destination="Kollam",
            agency=self.agency,
            distance=Decimal("145.00"),
            duration=Decimal("4.00"),
            base_fare=Decimal("420.00"),
            departure_time=(timezone.localtime() + timedelta(hours=2)).time().replace(second=0, microsecond=0),
            arrival_time=(timezone.localtime() + timedelta(hours=6)).time().replace(second=0, microsecond=0),
            frequency="Daily",
        )
        bus = Bus.objects.create(
            agency=self.agency,
            route=route,
            bus_number="KL-07-PA-2002",
            bus_type="ac_seater",
            total_seats=32,
            per_person_charge=Decimal("430.00"),
            amenities=["WiFi"],
        )

        self.assertFalse(BusSchedule.objects.filter(bus=bus).exists())

        response = self.client.post(
            reverse("search_buses"),
            {
                "source": "Kochi",
                "destination": "Kollam",
                "travel_date": timezone.localdate().isoformat(),
                "passengers": 1,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        returned_bus_numbers = {
            item["bus"]["bus_number"] for item in response.data["buses"]
        }
        self.assertIn("KL-07-PA-2002", returned_bus_numbers)
        self.assertTrue(BusSchedule.objects.filter(bus=bus, is_active=True).exists())

    def test_public_search_deduplicates_same_bus_same_trip_schedule_rows(self):
        duplicate_route = Route.objects.create(
            source="Kollam",
            destination="Kottayam",
            agency=self.agency,
            distance=Decimal("115.00"),
            duration=Decimal("2.50"),
            base_fare=Decimal("250.00"),
            departure_time=datetime(2026, 4, 2, 1, 0).time(),
            arrival_time=datetime(2026, 4, 2, 3, 0).time(),
            frequency="Daily",
        )
        duplicate_bus = Bus.objects.create(
            agency=self.agency,
            route=duplicate_route,
            bus_number="KL-04-567-87",
            bus_type="volvo",
            total_seats=45,
            per_person_charge=Decimal("250.00"),
            amenities=["wifi", "charging"],
        )
        departure_time = timezone.make_aware(datetime(2026, 4, 2, 1, 0))
        arrival_time = timezone.make_aware(datetime(2026, 4, 2, 3, 0))
        BusSchedule.objects.create(
            bus=duplicate_bus,
            departure_time=departure_time,
            arrival_time=arrival_time,
            available_seats=45,
            base_price=Decimal("250.00"),
            is_active=True,
        )
        BusSchedule.objects.create(
            bus=duplicate_bus,
            departure_time=departure_time,
            arrival_time=arrival_time,
            available_seats=45,
            base_price=Decimal("250.00"),
            is_active=True,
        )

        response = self.client.post(
            reverse("search_buses"),
            {
                "source": "Kollam",
                "destination": "Kottayam",
                "travel_date": "2026-04-02",
                "passengers": 1,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["buses"]), 1)
        self.assertEqual(response.data["message"], "Found 1 buses")
        self.assertEqual(response.data["buses"][0]["bus"]["bus_number"], "KL-04-567-87")

    def test_schedule_detail_tracks_favorite_bus_views_for_passenger(self):
        self.client.force_authenticate(self.user)

        first_response = self.client.get(
            reverse("schedule_detail", kwargs={"schedule_id": self.schedule.id})
        )
        second_response = self.client.get(
            reverse("schedule_detail", kwargs={"schedule_id": self.schedule.id})
        )

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_response.status_code, status.HTTP_200_OK)

        favorite_bus = FavoriteBus.objects.get(user=self.user, bus=self.bus)
        self.assertEqual(favorite_bus.view_count, 2)
        self.assertTrue(second_response.data["favorite_bus"]["is_favorite"])
        self.assertEqual(second_response.data["favorite_bus"]["view_count"], 2)

        stats_response = self.client.get(reverse("user_stats"))
        self.assertEqual(stats_response.status_code, status.HTTP_200_OK)
        self.assertEqual(stats_response.data["favorite_buses"], 1)
        self.assertEqual(
            stats_response.data["top_favorite_bus"]["bus_number"],
            self.bus.bus_number,
        )

    @patch("api.views._build_pricing_preview")
    def test_authenticated_search_creates_price_change_notifications(self, mock_pricing_preview):
        mock_pricing_preview.return_value = {
            "schedule_id": str(self.schedule.id),
            "base_price": 650.0,
            "predicted_price": 650.0,
            "final_price": 845.0,
            "demand_level": "High",
            "occupancy_rate": 82.0,
            "seats_remaining": self.schedule.available_seats,
            "price_breakdown": {
                "adjustments": [
                    {
                        "type": "Festival Pricing • Onam Festival Rush",
                        "amount": 117.0,
                        "percentage": 18.0,
                    },
                    {
                        "type": "Route Demand Premium",
                        "amount": 52.0,
                        "percentage": 8.0,
                    },
                    {
                        "type": "Group Booking Demand Premium",
                        "amount": 26.0,
                        "percentage": 4.0,
                    },
                ]
            },
            "confidence": 0.94,
            "discount_applied": {"amount": 0.0},
            "surge_info": {
                "surge_reasons": [
                    "Festival travel rush: Onam Festival Rush",
                    "Route demand spike",
                    "Group booking for 4 seats",
                ]
            },
            "price_trend": {},
        }

        self.client.force_authenticate(self.user)
        response = self.client.post(
            reverse("search_buses"),
            {
                "source": "Chennai",
                "destination": "Madurai",
                "travel_date": self.schedule.departure_time.date().isoformat(),
                "passengers": 4,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        titles = set(
            Notification.objects.filter(user=self.user).values_list("title", flat=True)
        )
        self.assertTrue(any(title.startswith("Festival Pricing Alert") for title in titles))
        self.assertTrue(any(title.startswith("High Demand Alert") for title in titles))
        self.assertTrue(any(title.startswith("Group Booking Premium Alert") for title in titles))

    @patch("api.views._build_pricing_preview")
    def test_schedule_detail_creates_deduped_price_change_notifications(
        self,
        mock_pricing_preview,
    ):
        mock_pricing_preview.return_value = {
            "schedule_id": str(self.schedule.id),
            "base_price": 650.0,
            "predicted_price": 650.0,
            "final_price": 812.0,
            "demand_level": "High",
            "occupancy_rate": 79.0,
            "seats_remaining": self.schedule.available_seats,
            "price_breakdown": {
                "adjustments": [
                    {
                        "type": "Festival Pricing • Onam Festival Rush",
                        "amount": 97.5,
                        "percentage": 15.0,
                    },
                    {
                        "type": "Route Demand Premium",
                        "amount": 32.5,
                        "percentage": 5.0,
                    },
                ]
            },
            "confidence": 0.91,
            "discount_applied": {"amount": 0.0},
            "surge_info": {
                "surge_reasons": [
                    "Festival travel rush: Onam Festival Rush",
                    "Route demand spike",
                ]
            },
            "price_trend": {},
        }

        self.client.force_authenticate(self.user)
        url = f"{reverse('schedule_detail', kwargs={'schedule_id': self.schedule.id})}?passengers=2"
        first_response = self.client.get(url)
        second_response = self.client.get(url)

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_response.status_code, status.HTTP_200_OK)

        demand_notifications = Notification.objects.filter(
            user=self.user,
            notification_type="high_demand",
        )
        self.assertEqual(demand_notifications.count(), 2)
        titles = set(demand_notifications.values_list("title", flat=True))
        self.assertTrue(any(title.startswith("Festival Pricing Alert") for title in titles))
        self.assertTrue(any(title.startswith("High Demand Alert") for title in titles))

    @patch("api.views._build_pricing_preview")
    def test_schedule_detail_creates_early_booking_festival_notification(
        self,
        mock_pricing_preview,
    ):
        future_schedule = BusSchedule.objects.create(
            bus=self.bus,
            departure_time=timezone.make_aware(datetime(2026, 12, 25, 21, 0)),
            arrival_time=timezone.make_aware(datetime(2026, 12, 26, 6, 30)),
            available_seats=32,
            base_price=Decimal("900.00"),
        )
        mock_pricing_preview.return_value = {
            "schedule_id": str(future_schedule.id),
            "base_price": 900.0,
            "predicted_price": 900.0,
            "final_price": 1040.0,
            "demand_level": "High",
            "occupancy_rate": 48.0,
            "seats_remaining": future_schedule.available_seats,
            "price_breakdown": {
                "adjustments": [
                    {
                        "type": "Festival Pricing • Christmas Travel Rush",
                        "amount": 140.0,
                        "percentage": 15.0,
                    }
                ]
            },
            "confidence": 0.92,
            "discount_applied": {"amount": 0.0},
            "surge_info": {
                "surge_reasons": [
                    "Festival travel rush: Christmas Travel Rush",
                ]
            },
            "price_trend": {},
        }

        self.client.force_authenticate(self.user)
        response = self.client.get(
            f"{reverse('schedule_detail', kwargs={'schedule_id': future_schedule.id})}?passengers=2"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        early_notification = Notification.objects.filter(
            user=self.user,
            notification_type="price_drop",
            title__startswith="Book Early Before Festival Rush",
        ).first()
        self.assertIsNotNone(early_notification)
        self.assertIn("avoid higher last-minute prices", early_notification.message)

    def test_my_bookings_endpoint_returns_newly_created_booking(self):
        self.client.force_authenticate(self.user)

        created_booking = Booking.objects.create(
            user=self.user,
            schedule=self.schedule,
            booking_reference="PASSBOOKNEW12345",
            passenger_name="Passenger User",
            passenger_email=self.user.email,
            passenger_phone="9000000001",
            seat_numbers=["2A"],
            base_fare=Decimal("650.00"),
            dynamic_price=Decimal("650.00"),
            final_price=Decimal("650.00"),
            booking_status="confirmed",
            payment_status="paid",
            loyalty_points_earned=3,
            pricing_context={"final_price": 650.0},
        )

        response = self.client.get("/api/booking/my_bookings/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        returned_ids = {item["id"] for item in response.data}
        self.assertIn(str(created_booking.id), returned_ids)

    def test_favorite_buses_endpoint_returns_tracked_bus(self):
        FavoriteBus.objects.create(
            user=self.user,
            bus=self.bus,
            view_count=3,
        )
        self.client.force_authenticate(self.user)

        response = self.client.get(reverse("favorite_buses"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(
            response.data["favorite_buses"][0]["bus_number"],
            self.bus.bus_number,
        )

    def test_favorite_buses_page_requires_auth_and_renders(self):
        anonymous_response = self.client.get(reverse("passenger_favorite_buses"))
        self.assertEqual(anonymous_response.status_code, status.HTTP_302_FOUND)
        self.assertIn(reverse("login_page"), anonymous_response.url)

        self.client.login(username="passenger", password="pass12345")
        response = self.client.get(reverse("passenger_favorite_buses"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertContains(response, "Favorite Buses")

    def test_public_search_for_today_excludes_finished_schedules_but_keeps_running_ones(self):
        running_bus = Bus.objects.create(
            agency=self.agency,
            route=self.route,
            bus_number="TN-01-PA-2200",
            bus_type="ac_seater",
            total_seats=30,
            amenities=["WiFi"],
        )
        finished_bus = Bus.objects.create(
            agency=self.agency,
            route=self.route,
            bus_number="TN-01-PA-2201",
            bus_type="ac_seater",
            total_seats=30,
            amenities=["WiFi"],
        )
        BusSchedule.objects.create(
            bus=running_bus,
            departure_time=timezone.now() - timedelta(minutes=45),
            arrival_time=timezone.now() + timedelta(hours=5),
            available_seats=26,
            base_price=Decimal("640.00"),
        )
        BusSchedule.objects.create(
            bus=finished_bus,
            departure_time=timezone.now() - timedelta(hours=7),
            arrival_time=timezone.now() - timedelta(minutes=15),
            available_seats=18,
            base_price=Decimal("640.00"),
        )

        response = self.client.post(
            reverse("search_buses"),
            {
                "source": "Chennai",
                "destination": "Madurai",
                "travel_date": timezone.localdate().isoformat(),
                "passengers": 1,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        returned_bus_numbers = {
            item["bus"]["bus_number"] for item in response.data["buses"]
        }
        self.assertIn("TN-01-PA-2200", returned_bus_numbers)
        self.assertNotIn("TN-01-PA-2201", returned_bus_numbers)

    def test_schedule_detail_resolves_finished_schedule_to_live_bus_schedule(self):
        live_bus = Bus.objects.create(
            agency=self.agency,
            route=self.route,
            bus_number="TN-01-PA-3300",
            bus_type="ac_seater",
            total_seats=32,
            amenities=["WiFi", "Water"],
        )
        finished_schedule = BusSchedule.objects.create(
            bus=live_bus,
            departure_time=timezone.now() - timedelta(hours=10),
            arrival_time=timezone.now() - timedelta(hours=2),
            available_seats=18,
            base_price=Decimal("650.00"),
        )
        active_schedule = BusSchedule.objects.create(
            bus=live_bus,
            departure_time=timezone.now() - timedelta(minutes=30),
            arrival_time=timezone.now() + timedelta(hours=7),
            available_seats=20,
            base_price=Decimal("650.00"),
        )

        response = self.client.get(
            reverse("schedule_detail", kwargs={"schedule_id": finished_schedule.id})
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], str(active_schedule.id))
        self.assertEqual(response.data["requested_schedule_id"], str(finished_schedule.id))
        self.assertTrue(response.data["resolved_from_finished_schedule"])

    def test_public_places_endpoint_returns_real_place_options(self):
        response = self.client.get("/api/search/places/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("places", response.data)
        self.assertGreater(response.data["count"], 0)
        self.assertIn("Chennai", response.data["places"])
        self.assertIn("Madurai", response.data["places"])

        filtered_response = self.client.get("/api/search/places/?q=chen")
        self.assertEqual(filtered_response.status_code, status.HTTP_200_OK)
        self.assertTrue(
            any("chen" in place.lower() for place in filtered_response.data["places"])
        )

    def test_upcoming_trips_returns_confirmed_future_bookings(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("upcoming_trips"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["upcoming_trips"][0]["booking_reference"], self.booking.booking_reference)

    def test_loyalty_points_endpoint_returns_balance_and_history(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("loyalty_points"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["current_balance"], 12)
        self.assertEqual(response.data["membership"]["plan_type"], "silver")
        self.assertGreaterEqual(len(response.data["transactions"]), 1)
        self.assertTrue(
            any(item["transaction_type"] == "earned" for item in response.data["transactions"])
        )

    def test_paid_membership_requires_payment_method_before_activation(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("membership"),
            {"plan": "gold"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Payment method is required", response.data["error"])

        self.user.refresh_from_db()
        self.assertEqual(self.user.membership_type, "silver")
        self.assertFalse(MembershipPayment.objects.filter(user=self.user, plan_type="gold").exists())

    def test_paid_membership_activation_creates_membership_payment(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("membership"),
            {"plan": "gold", "payment_method": "upi"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["membership_type"], "gold")
        self.assertIn("payment", response.data)
        self.assertEqual(response.data["payment"]["payment_method"], "upi")
        self.assertEqual(response.data["payment"]["plan_type"], "gold")
        self.assertTrue(response.data["payment"]["is_successful"])

        self.user.refresh_from_db()
        self.assertEqual(self.user.membership_type, "gold")
        self.assertTrue(MembershipPayment.objects.filter(user=self.user, plan_type="gold", is_successful=True).exists())

    def test_cancellation_uses_membership_policy_and_reverses_points(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("cancel_booking", kwargs={"booking_id": str(self.booking.id)}),
            {"reason": "Plan changed"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["membership_plan"], "Silver")
        self.assertEqual(response.data["refund_percent"], 50.0)
        self.assertEqual(response.data["loyalty_points_reversed"], 6)
        self.assertTrue(response.data["cancellation_reference"].startswith("CAN"))

        self.user.refresh_from_db()
        self.booking.refresh_from_db()
        self.assertEqual(self.user.loyalty_points, 6)
        self.assertEqual(self.booking.booking_status, "cancelled")
        self.assertEqual(
            self.booking.cancellation_record.cancellation_reference,
            response.data["cancellation_reference"],
        )
        self.assertTrue(
            LoyaltyPoints.objects.filter(
                booking=self.booking,
                transaction_type="reversed",
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                user=self.user,
                notification_type="booking_cancellation",
            ).exists()
        )

    @patch("api.views.FraudDetectionService.analyze_booking")
    @patch("api.views.DynamicPricingService.calculate_dynamic_price")
    def test_booking_creation_applies_membership_rewards_and_notifications(
        self,
        mock_calculate_dynamic_price,
        mock_analyze_booking,
    ):
        gold_user = self.create_user("gold-user", "gold-user@example.com")
        gold_user.membership_type = "gold"
        gold_user.save(update_fields=["membership_type"])
        Membership.objects.update_or_create(
            user=gold_user,
            defaults={
                "plan_type": "gold",
                "monthly_price": Decimal("299.00"),
                "discount_percentage": 15,
                "status": "active",
            },
        )

        mock_calculate_dynamic_price.return_value = {
            "schedule_id": str(self.schedule.id),
            "base_price": 700.0,
            "predicted_price": 660.0,
            "final_price": 620.0,
            "demand_level": "High",
            "occupancy_rate": 40.0,
            "seats_remaining": self.schedule.available_seats,
            "price_breakdown": {},
            "confidence": 0.95,
            "discount_applied": {"amount": 80.0},
            "surge_info": {},
            "price_trend": {},
        }
        mock_analyze_booking.return_value = {
            "is_fraud": False,
            "risk_score": 12.0,
            "ml_prediction": {},
            "rule_based_alerts": [],
            "action_required": {"requires_action": False, "action_type": "none"},
            "recommendations": [],
            "analysis_timestamp": timezone.now().isoformat(),
        }

        self.client.force_authenticate(gold_user)
        response = self.client.post(
            reverse("create_booking"),
            {
                "schedule_id": str(self.schedule.id),
                "passenger_name": "Gold User",
                "passenger_email": gold_user.email,
                "passenger_phone": "9111111111",
                "seat_numbers": ["3A", "3B"],
                "payment_method": "upi",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        booking = Booking.objects.get(id=response.data["booking"]["id"])
        payment = Payment.objects.get(booking=booking)
        gold_user.refresh_from_db()
        self.assertEqual(booking.loyalty_points_earned, 12)
        self.assertEqual(gold_user.loyalty_points, 12)
        self.assertEqual(booking.payment_status, "paid")
        self.assertTrue(payment.is_successful)
        self.assertEqual(payment.payment_method, "upi")
        self.assertTrue(
            Notification.objects.filter(
                user=gold_user,
                notification_type="price_drop",
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                user=gold_user,
                notification_type="high_demand",
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                user=gold_user,
                notification_type="loyalty_reward",
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                user=gold_user,
                notification_type="payment_success",
            ).exists()
        )
        self.assertTrue(
            SavedRoute.objects.filter(
                user=gold_user,
                source="Chennai",
                destination="Madurai",
            ).exists()
        )

    @patch("api.views.FraudDetectionService.analyze_booking")
    @patch("api.views.DynamicPricingService.calculate_dynamic_price")
    def test_booking_allows_schedule_that_has_already_started_but_not_finished(
        self,
        mock_calculate_dynamic_price,
        mock_analyze_booking,
    ):
        self.schedule.departure_time = timezone.now() - timedelta(minutes=10)
        self.schedule.arrival_time = timezone.now() + timedelta(hours=5)
        self.schedule.save(update_fields=["departure_time", "arrival_time"])

        mock_calculate_dynamic_price.return_value = {
            "schedule_id": str(self.schedule.id),
            "base_price": 700.0,
            "predicted_price": 700.0,
            "final_price": 700.0,
            "demand_level": "High",
            "occupancy_rate": 40.0,
            "seats_remaining": self.schedule.available_seats,
            "price_breakdown": {},
            "confidence": 0.95,
            "discount_applied": {"amount": 0.0},
            "surge_info": {},
            "price_trend": {},
        }
        mock_analyze_booking.return_value = {
            "is_fraud": False,
            "risk_score": 12.0,
            "ml_prediction": {},
            "rule_based_alerts": [],
            "action_required": {"requires_action": False, "action_type": "none"},
            "recommendations": [],
            "analysis_timestamp": timezone.now().isoformat(),
        }

        self.client.force_authenticate(self.user)
        response = self.client.post(
            reverse("create_booking"),
            {
                "schedule_id": str(self.schedule.id),
                "passenger_name": "Passenger User",
                "passenger_email": self.user.email,
                "passenger_phone": "9000000001",
                "seat_numbers": ["5A"],
                "payment_method": "upi",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["booking"]["payment_status"], "paid")
        self.assertEqual(response.data["booking"]["seat_numbers"], ["5A"])
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.available_seats, 37)
        mock_calculate_dynamic_price.assert_called_once()
        mock_analyze_booking.assert_called_once()

    @patch("api.views.FraudDetectionService.analyze_booking")
    @patch("api.views.DynamicPricingService.calculate_dynamic_price")
    def test_booking_rejects_schedule_that_has_already_finished(
        self,
        mock_calculate_dynamic_price,
        mock_analyze_booking,
    ):
        self.schedule.departure_time = timezone.now() - timedelta(hours=6)
        self.schedule.arrival_time = timezone.now() - timedelta(minutes=5)
        self.schedule.save(update_fields=["departure_time", "arrival_time"])

        self.client.force_authenticate(self.user)
        response = self.client.post(
            reverse("create_booking"),
            {
                "schedule_id": str(self.schedule.id),
                "passenger_name": "Passenger User",
                "passenger_email": self.user.email,
                "passenger_phone": "9000000001",
                "seat_numbers": ["5A"],
                "payment_method": "upi",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("already finished", response.data["error"])
        mock_calculate_dynamic_price.assert_not_called()
        mock_analyze_booking.assert_not_called()

    @patch("api.views.FraudDetectionService.analyze_booking")
    @patch("api.views.DynamicPricingService.calculate_dynamic_price")
    def test_female_booking_prioritizes_pink_seats_when_available(
        self,
        mock_calculate_dynamic_price,
        mock_analyze_booking,
    ):
        female_user = self.create_user(
            "female-passenger",
            "female-passenger@example.com",
            gender="female",
        )
        pink_bus = Bus.objects.create(
            agency=self.agency,
            route=self.route,
            bus_number="TN-01-PA-2002",
            bus_type="ac_seater",
            total_seats=4,
            amenities=["WiFi"],
        )
        pink_schedule = BusSchedule.objects.create(
            bus=pink_bus,
            departure_time=timezone.now() + timedelta(days=3),
            arrival_time=timezone.now() + timedelta(days=3, hours=8),
            available_seats=4,
            base_price=Decimal("650.00"),
        )
        Seat.objects.create(
            bus=pink_bus,
            seat_number="P1",
            seat_label="P1",
            row_number=1,
            column_number=1,
            is_pink_seat=True,
        )
        Seat.objects.create(
            bus=pink_bus,
            seat_number="P2",
            seat_label="P2",
            row_number=1,
            column_number=2,
            is_pink_seat=True,
        )
        Seat.objects.create(
            bus=pink_bus,
            seat_number="S1",
            seat_label="S1",
            row_number=2,
            column_number=1,
        )
        Seat.objects.create(
            bus=pink_bus,
            seat_number="S2",
            seat_label="S2",
            row_number=2,
            column_number=2,
        )

        mock_calculate_dynamic_price.return_value = {
            "schedule_id": str(pink_schedule.id),
            "base_price": 650.0,
            "predicted_price": 650.0,
            "final_price": 650.0,
            "demand_level": "Medium",
            "occupancy_rate": 0.0,
            "seats_remaining": pink_schedule.available_seats,
            "price_breakdown": {},
            "confidence": 0.91,
            "discount_applied": {"amount": 0.0},
            "surge_info": {},
            "price_trend": {},
        }
        mock_analyze_booking.return_value = {
            "is_fraud": False,
            "risk_score": 10.0,
            "ml_prediction": {},
            "rule_based_alerts": [],
            "action_required": {"requires_action": False, "action_type": "none"},
            "recommendations": [],
            "analysis_timestamp": timezone.now().isoformat(),
        }

        self.client.force_authenticate(female_user)
        response = self.client.post(
            reverse("create_booking"),
            {
                "schedule_id": str(pink_schedule.id),
                "passenger_name": "Female Passenger",
                "passenger_email": female_user.email,
                "passenger_phone": "9333333333",
                "seat_numbers": ["S1", "S2"],
                "payment_method": "upi",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["booking"]["seat_numbers"], ["S1", "S2"])
        self.assertTrue(response.data["women_safety_assignment"]["applied"])

    @patch("api.views.FraudDetectionService.analyze_booking")
    @patch("api.views.DynamicPricingService.calculate_dynamic_price")
    def test_female_booking_marks_adjacent_seat_as_women_only_and_blocks_male_booking(
        self,
        mock_calculate_dynamic_price,
        mock_analyze_booking,
    ):
        female_user = self.create_user(
            "female-nearby",
            "female-nearby@example.com",
            gender="female",
        )
        male_user = self.create_user(
            "male-nearby",
            "male-nearby@example.com",
            gender="male",
        )
        women_bus = Bus.objects.create(
            agency=self.agency,
            route=self.route,
            bus_number="TN-01-PA-3003",
            bus_type="ac_seater",
            total_seats=4,
            amenities=["WiFi"],
        )
        women_schedule = BusSchedule.objects.create(
            bus=women_bus,
            departure_time=timezone.now() + timedelta(days=4),
            arrival_time=timezone.now() + timedelta(days=4, hours=8),
            available_seats=4,
            base_price=Decimal("700.00"),
        )
        Seat.objects.create(
            bus=women_bus,
            seat_number="1A",
            seat_label="1A",
            row_number=1,
            column_number=1,
        )
        Seat.objects.create(
            bus=women_bus,
            seat_number="1B",
            seat_label="1B",
            row_number=1,
            column_number=2,
        )
        Seat.objects.create(
            bus=women_bus,
            seat_number="2A",
            seat_label="2A",
            row_number=2,
            column_number=1,
        )
        Seat.objects.create(
            bus=women_bus,
            seat_number="2B",
            seat_label="2B",
            row_number=2,
            column_number=2,
        )

        mock_calculate_dynamic_price.return_value = {
            "schedule_id": str(women_schedule.id),
            "base_price": 700.0,
            "predicted_price": 700.0,
            "final_price": 700.0,
            "demand_level": "Medium",
            "occupancy_rate": 0.0,
            "seats_remaining": women_schedule.available_seats,
            "price_breakdown": {},
            "confidence": 0.94,
            "discount_applied": {"amount": 0.0},
            "surge_info": {},
            "price_trend": {},
        }
        mock_analyze_booking.return_value = {
            "is_fraud": False,
            "risk_score": 8.0,
            "ml_prediction": {},
            "rule_based_alerts": [],
            "action_required": {"requires_action": False, "action_type": "none"},
            "recommendations": [],
            "analysis_timestamp": timezone.now().isoformat(),
        }

        self.client.force_authenticate(female_user)
        response = self.client.post(
            reverse("create_booking"),
            {
                "schedule_id": str(women_schedule.id),
                "passenger_name": "Female Nearby",
                "passenger_email": female_user.email,
                "passenger_phone": "9444444444",
                "seat_numbers": ["1A"],
                "payment_method": "upi",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            response.data["women_safety_assignment"]["adjacent_protection_applied"]
        )
        self.assertEqual(
            response.data["women_safety_assignment"]["protected_adjacent_seats"],
            ["1B"],
        )

        detail_response = self.client.get(
            reverse("schedule_detail", kwargs={"schedule_id": women_schedule.id})
        )
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        seat_map = {
            seat["seat_number"]: seat
            for seat in detail_response.data["seat_map"]
        }
        self.assertTrue(seat_map["1A"]["is_woman_occupied"])
        self.assertTrue(seat_map["1A"]["is_pink_seat"])
        self.assertTrue(seat_map["1B"]["is_dynamic_women_only"])
        self.assertTrue(seat_map["1B"]["is_pink_seat"])
        self.assertIn("1A", detail_response.data["women_priority"]["pink_seat_numbers"])
        self.assertIn("1B", detail_response.data["women_priority"]["pink_seat_numbers"])
        self.assertFalse(seat_map["2A"].get("is_dynamic_women_only", False))
        self.assertNotIn("2B", detail_response.data["women_priority"]["pink_seat_numbers"])

        self.client.force_authenticate(male_user)
        blocked_response = self.client.post(
            reverse("create_booking"),
            {
                "schedule_id": str(women_schedule.id),
                "passenger_name": "Male Nearby",
                "passenger_email": male_user.email,
                "passenger_phone": "9555555555",
                "seat_numbers": ["1B"],
                "payment_method": "upi",
            },
            format="json",
        )

        self.assertEqual(blocked_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("women-only", blocked_response.data["error"])
        self.assertEqual(blocked_response.data["restricted_seats"], ["1B"])

    @patch("api.views.FraudDetectionService.analyze_booking")
    @patch("api.views.DynamicPricingService.calculate_dynamic_price")
    def test_numeric_seat_layout_protects_front_back_and_same_side_neighbors(
        self,
        mock_calculate_dynamic_price,
        mock_analyze_booking,
    ):
        female_user = self.create_user(
            "female-numeric-layout",
            "female-numeric-layout@example.com",
            gender="female",
        )
        male_user = self.create_user(
            "male-numeric-layout",
            "male-numeric-layout@example.com",
            gender="male",
        )
        layout_bus = Bus.objects.create(
            agency=self.agency,
            route=self.route,
            bus_number="TN-01-PA-3011",
            bus_type="ac_seater",
            total_seats=12,
            amenities=["WiFi"],
        )
        layout_schedule = BusSchedule.objects.create(
            bus=layout_bus,
            departure_time=timezone.now() + timedelta(days=7),
            arrival_time=timezone.now() + timedelta(days=7, hours=8),
            available_seats=12,
            base_price=Decimal("720.00"),
        )

        layout_seats = [
            ("9", 3, 1, False),
            ("10", 3, 2, True),
            ("11", 3, 3, True),
            ("12", 3, 4, False),
            ("13", 4, 1, False),
            ("14", 4, 2, True),
            ("15", 4, 3, True),
            ("16", 4, 4, False),
            ("17", 5, 1, False),
            ("18", 5, 2, True),
            ("19", 5, 3, True),
            ("20", 5, 4, False),
        ]
        for seat_number, row_number, column_number, is_aisle in layout_seats:
            Seat.objects.create(
                bus=layout_bus,
                seat_number=seat_number,
                seat_label=seat_number,
                row_number=row_number,
                column_number=column_number,
                is_aisle=is_aisle,
            )

        mock_calculate_dynamic_price.return_value = {
            "schedule_id": str(layout_schedule.id),
            "base_price": 720.0,
            "predicted_price": 720.0,
            "final_price": 720.0,
            "demand_level": "Medium",
            "occupancy_rate": 0.0,
            "seats_remaining": layout_schedule.available_seats,
            "price_breakdown": {},
            "confidence": 0.94,
            "discount_applied": {"amount": 0.0},
            "surge_info": {},
            "price_trend": {},
        }
        mock_analyze_booking.return_value = {
            "is_fraud": False,
            "risk_score": 7.0,
            "ml_prediction": {},
            "rule_based_alerts": [],
            "action_required": {"requires_action": False, "action_type": "none"},
            "recommendations": [],
            "analysis_timestamp": timezone.now().isoformat(),
        }

        self.client.force_authenticate(female_user)
        response = self.client.post(
            reverse("create_booking"),
            {
                "schedule_id": str(layout_schedule.id),
                "passenger_name": "Female Numeric",
                "passenger_email": female_user.email,
                "passenger_phone": "9444477777",
                "seat_numbers": ["15"],
                "payment_method": "upi",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            response.data["women_safety_assignment"]["protected_adjacent_seats"],
            ["16"],
        )

        detail_response = self.client.get(
            reverse("schedule_detail", kwargs={"schedule_id": layout_schedule.id})
        )
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        seat_map = {
            seat["seat_number"]: seat
            for seat in detail_response.data["seat_map"]
        }
        self.assertTrue(seat_map["15"]["is_woman_occupied"])
        self.assertTrue(seat_map["16"]["is_dynamic_women_only"])
        self.assertFalse(seat_map["11"].get("is_dynamic_women_only", False))
        self.assertFalse(seat_map["19"].get("is_dynamic_women_only", False))
        self.assertFalse(seat_map["14"].get("is_dynamic_women_only", False))
        self.assertFalse(seat_map["12"].get("is_dynamic_women_only", False))
        self.assertFalse(seat_map["20"].get("is_dynamic_women_only", False))

        self.client.force_authenticate(male_user)
        for restricted_seat in ["16"]:
            blocked_response = self.client.post(
                reverse("create_booking"),
                {
                    "schedule_id": str(layout_schedule.id),
                    "passenger_name": "Male Numeric",
                    "passenger_email": male_user.email,
                    "passenger_phone": "9555566666",
                    "seat_numbers": [restricted_seat],
                    "payment_method": "upi",
                },
                format="json",
            )
            self.assertEqual(blocked_response.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("women-only", blocked_response.data["error"])
            self.assertEqual(blocked_response.data["restricted_seats"], [restricted_seat])

    @patch("api.views.FraudDetectionService.analyze_booking")
    @patch("api.views.DynamicPricingService.calculate_dynamic_price")
    def test_new_bus_auto_generates_seats_and_shows_pink_protection_to_male_user(
        self,
        mock_calculate_dynamic_price,
        mock_analyze_booking,
    ):
        female_user = self.create_user(
            "female-auto-layout",
            "female-auto-layout@example.com",
            gender="female",
        )
        male_user = self.create_user(
            "male-auto-layout",
            "male-auto-layout@example.com",
            gender="male",
        )
        auto_bus = Bus.objects.create(
            agency=self.agency,
            route=self.route,
            bus_number="TN-01-PA-3012",
            bus_type="ac_seater",
            total_seats=20,
            amenities=["WiFi"],
        )
        auto_schedule = BusSchedule.objects.create(
            bus=auto_bus,
            departure_time=timezone.now() + timedelta(days=8),
            arrival_time=timezone.now() + timedelta(days=8, hours=8),
            available_seats=20,
            base_price=Decimal("730.00"),
        )

        self.assertEqual(Seat.objects.filter(bus=auto_bus).count(), 0)

        mock_calculate_dynamic_price.return_value = {
            "schedule_id": str(auto_schedule.id),
            "base_price": 730.0,
            "predicted_price": 730.0,
            "final_price": 730.0,
            "demand_level": "Medium",
            "occupancy_rate": 0.0,
            "seats_remaining": auto_schedule.available_seats,
            "price_breakdown": {},
            "confidence": 0.94,
            "discount_applied": {"amount": 0.0},
            "surge_info": {},
            "price_trend": {},
        }
        mock_analyze_booking.return_value = {
            "is_fraud": False,
            "risk_score": 7.0,
            "ml_prediction": {},
            "rule_based_alerts": [],
            "action_required": {"requires_action": False, "action_type": "none"},
            "recommendations": [],
            "analysis_timestamp": timezone.now().isoformat(),
        }

        self.client.force_authenticate(female_user)
        create_response = self.client.post(
            reverse("create_booking"),
            {
                "schedule_id": str(auto_schedule.id),
                "passenger_name": "Female Auto Layout",
                "passenger_email": female_user.email,
                "passenger_phone": "9444411111",
                "seat_numbers": ["4C"],
                "payment_method": "upi",
            },
            format="json",
        )

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertGreater(Seat.objects.filter(bus=auto_bus, is_active=True).count(), 0)
        self.assertEqual(
            create_response.data["women_safety_assignment"]["protected_adjacent_seats"],
            ["4D"],
        )

        self.client.force_authenticate(male_user)
        detail_response = self.client.get(
            reverse("schedule_detail", kwargs={"schedule_id": auto_schedule.id})
        )
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)

        seat_map = {
            str(seat["seat_number"]): seat
            for seat in detail_response.data["seat_map"]
        }
        self.assertTrue(seat_map["4C"]["is_woman_occupied"])
        self.assertTrue(seat_map["4C"]["is_pink_seat"])
        self.assertTrue(seat_map["4D"]["is_pink_seat"])
        self.assertFalse(seat_map["3C"].get("is_pink_seat", False))
        self.assertFalse(seat_map["5C"].get("is_pink_seat", False))
        self.assertTrue(seat_map["4D"]["male_restricted"])
        self.assertFalse(seat_map["3C"].get("male_restricted", False))
        self.assertFalse(seat_map["5C"].get("male_restricted", False))

    def test_new_bus_shows_no_initial_pink_seats_before_any_woman_booking(self):
        neutral_bus = Bus.objects.create(
            agency=self.agency,
            route=self.route,
            bus_number="TN-01-PA-3013",
            bus_type="ac_seater",
            total_seats=12,
            amenities=["WiFi"],
        )
        neutral_schedule = BusSchedule.objects.create(
            bus=neutral_bus,
            departure_time=timezone.now() + timedelta(days=9),
            arrival_time=timezone.now() + timedelta(days=9, hours=8),
            available_seats=12,
            base_price=Decimal("710.00"),
        )

        response = self.client.get(
            reverse("schedule_detail", kwargs={"schedule_id": neutral_schedule.id})
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["women_priority"]["pink_seat_count"], 0)
        self.assertEqual(response.data["women_priority"]["pink_seat_numbers"], [])
        for seat in response.data["seat_map"]:
            self.assertFalse(seat.get("is_pink_seat", False))
            self.assertFalse(seat.get("male_restricted", False))

    @patch("api.views.FraudDetectionService.analyze_booking")
    @patch("api.views.DynamicPricingService.calculate_dynamic_price")
    def test_cancelling_female_booking_releases_adjacent_women_only_seat(
        self,
        mock_calculate_dynamic_price,
        mock_analyze_booking,
    ):
        female_user = self.create_user(
            "female-cancel-nearby",
            "female-cancel-nearby@example.com",
            gender="female",
        )
        male_user = self.create_user(
            "male-cancel-nearby",
            "male-cancel-nearby@example.com",
            gender="male",
        )
        release_bus = Bus.objects.create(
            agency=self.agency,
            route=self.route,
            bus_number="TN-01-PA-3004",
            bus_type="ac_seater",
            total_seats=4,
            amenities=["WiFi"],
        )
        release_schedule = BusSchedule.objects.create(
            bus=release_bus,
            departure_time=timezone.now() + timedelta(days=5),
            arrival_time=timezone.now() + timedelta(days=5, hours=8),
            available_seats=4,
            base_price=Decimal("700.00"),
        )
        Seat.objects.create(
            bus=release_bus,
            seat_number="3A",
            seat_label="3A",
            row_number=3,
            column_number=1,
        )
        Seat.objects.create(
            bus=release_bus,
            seat_number="3B",
            seat_label="3B",
            row_number=3,
            column_number=2,
        )
        Seat.objects.create(
            bus=release_bus,
            seat_number="4A",
            seat_label="4A",
            row_number=4,
            column_number=1,
        )
        Seat.objects.create(
            bus=release_bus,
            seat_number="4B",
            seat_label="4B",
            row_number=4,
            column_number=2,
        )

        mock_calculate_dynamic_price.return_value = {
            "schedule_id": str(release_schedule.id),
            "base_price": 700.0,
            "predicted_price": 700.0,
            "final_price": 700.0,
            "demand_level": "Medium",
            "occupancy_rate": 0.0,
            "seats_remaining": release_schedule.available_seats,
            "price_breakdown": {},
            "confidence": 0.94,
            "discount_applied": {"amount": 0.0},
            "surge_info": {},
            "price_trend": {},
        }
        mock_analyze_booking.return_value = {
            "is_fraud": False,
            "risk_score": 8.0,
            "ml_prediction": {},
            "rule_based_alerts": [],
            "action_required": {"requires_action": False, "action_type": "none"},
            "recommendations": [],
            "analysis_timestamp": timezone.now().isoformat(),
        }

        self.client.force_authenticate(female_user)
        create_response = self.client.post(
            reverse("create_booking"),
            {
                "schedule_id": str(release_schedule.id),
                "passenger_name": "Female Release",
                "passenger_email": female_user.email,
                "passenger_phone": "9666666666",
                "seat_numbers": ["3A"],
                "payment_method": "upi",
            },
            format="json",
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        booking_id = create_response.data["booking"]["id"]

        cancel_response = self.client.post(
            reverse("cancel_booking", kwargs={"booking_id": booking_id}),
            {
                "reason": "Changed plan",
            },
            format="json",
        )
        self.assertEqual(cancel_response.status_code, status.HTTP_200_OK)

        self.client.force_authenticate(male_user)
        male_response = self.client.post(
            reverse("create_booking"),
            {
                "schedule_id": str(release_schedule.id),
                "passenger_name": "Male Release",
                "passenger_email": male_user.email,
                "passenger_phone": "9777777777",
                "seat_numbers": ["3B"],
                "payment_method": "upi",
            },
            format="json",
        )

        self.assertEqual(male_response.status_code, status.HTTP_201_CREATED)

    @patch("api.views.FraudDetectionService.analyze_booking")
    @patch("api.views.DynamicPricingService.calculate_dynamic_price")
    def test_booking_gender_must_match_registered_profile_gender(
        self,
        mock_calculate_dynamic_price,
        mock_analyze_booking,
    ):
        male_user = self.create_user(
            "male-profile-check",
            "male-profile-check@example.com",
            gender="male",
        )
        strict_bus = Bus.objects.create(
            agency=self.agency,
            route=self.route,
            bus_number="TN-01-PA-3010",
            bus_type="ac_seater",
            total_seats=2,
            amenities=["WiFi"],
        )
        strict_schedule = BusSchedule.objects.create(
            bus=strict_bus,
            departure_time=timezone.now() + timedelta(days=6),
            arrival_time=timezone.now() + timedelta(days=6, hours=8),
            available_seats=2,
            base_price=Decimal("650.00"),
        )
        Seat.objects.create(
            bus=strict_bus,
            seat_number="5A",
            seat_label="5A",
            row_number=5,
            column_number=1,
        )
        Seat.objects.create(
            bus=strict_bus,
            seat_number="5B",
            seat_label="5B",
            row_number=5,
            column_number=2,
        )

        mock_calculate_dynamic_price.return_value = {
            "schedule_id": str(strict_schedule.id),
            "base_price": 650.0,
            "predicted_price": 650.0,
            "final_price": 650.0,
            "demand_level": "Medium",
            "occupancy_rate": 0.0,
            "seats_remaining": strict_schedule.available_seats,
            "price_breakdown": {},
            "confidence": 0.93,
            "discount_applied": {"amount": 0.0},
            "surge_info": {},
            "price_trend": {},
        }
        mock_analyze_booking.return_value = {
            "is_fraud": False,
            "risk_score": 5.0,
            "ml_prediction": {},
            "rule_based_alerts": [],
            "action_required": {"requires_action": False, "action_type": "none"},
            "recommendations": [],
            "analysis_timestamp": timezone.now().isoformat(),
        }

        self.client.force_authenticate(male_user)
        response = self.client.post(
            reverse("create_booking"),
            {
                "schedule_id": str(strict_schedule.id),
                "passenger_name": "Male Profile Check",
                "passenger_email": male_user.email,
                "passenger_phone": "9444488888",
                "seat_numbers": ["5A"],
                "payment_method": "upi",
                "passenger_gender": "female",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("match your registered profile gender", response.data["error"])
        self.assertEqual(response.data["profile_gender"], "male")

    def test_saved_routes_endpoint_supports_manual_create_and_delete(self):
        self.client.force_login(self.user)

        create_response = self.client.post(
            reverse("saved_routes"),
            {
                "source": "Kochi",
                "destination": "Kollam",
            },
            format="json",
        )

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        saved_route_id = create_response.data["saved_route"]["id"]

        list_response = self.client.get(reverse("saved_routes"))
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(list_response.data["count"], 1)

        delete_response = self.client.delete(
            reverse("saved_route_detail", kwargs={"saved_route_id": saved_route_id})
        )
        self.assertEqual(delete_response.status_code, status.HTTP_200_OK)
        self.assertFalse(SavedRoute.objects.filter(id=saved_route_id).exists())

    def test_passenger_pretty_routes_enforce_auth_and_render_pages(self):
        dashboard_response = self.client.get(reverse("passenger_dashboard"))
        self.assertEqual(dashboard_response.status_code, status.HTTP_302_FOUND)
        self.assertIn(reverse("login_page"), dashboard_response["Location"])

        public_search_response = self.client.get(reverse("passenger_search_buses"))
        self.assertEqual(public_search_response.status_code, status.HTTP_200_OK)
        self.assertContains(public_search_response, 'id="routeSearchForm"')

        self.client.force_login(self.user)
        self.assertEqual(
            self.client.get(reverse("passenger_dashboard")).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(reverse("passenger_upcoming_trips")).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(reverse("passenger_booking_history")).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(reverse("passenger_saved_routes")).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(reverse("passenger_location_reminder")).status_code,
            status.HTTP_200_OK,
        )
        detail_response = self.client.get(
            reverse("passenger_bus_detail", kwargs={"schedule_id": self.schedule.id})
        )
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertContains(detail_response, "Route Stops & Reaching Time")

    def test_operator_is_redirected_away_from_passenger_dashboard(self):
        operator = self.create_user(
            "passenger-owner-redirect",
            "passenger-owner-redirect@example.com",
            role="bus_owner",
        )
        self.client.force_login(operator)

        response = self.client.get(reverse("passenger_dashboard"))
        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        self.assertEqual(response["Location"], reverse("owner_dashboard"))


class OperatorApiTests(BaseApiTestCase):
    def setUp(self):
        self.operator = self.create_user("operator", "operator@example.com", role="bus_owner")
        self.agency = BusAgency.objects.create(
            name="Operator Agency",
            owner=self.operator,
            contact_email="operator-agency@example.com",
            contact_phone="8888888888",
            address="Operator Address",
        )
        self.route = Route.objects.create(
            source="Bengaluru",
            destination="Mysuru",
            agency=self.agency,
            distance=Decimal("150.00"),
            duration=Decimal("3.30"),
            base_fare=Decimal("350.00"),
        )
        self.bus = Bus.objects.create(
            agency=self.agency,
            route=self.route,
            bus_number="KA-09-OP-2002",
            bus_type="ac_seater",
            total_seats=2,
            amenities=["Charging"],
        )
        self.schedule = BusSchedule.objects.create(
            bus=self.bus,
            departure_time=timezone.now() + timedelta(days=1),
            arrival_time=timezone.now() + timedelta(days=1, hours=4),
            available_seats=2,
            base_price=Decimal("350.00"),
        )

    def test_operator_can_upsert_stops_and_update_status(self):
        self.client.force_authenticate(self.operator)

        create_response = self.client.post(
            reverse("owner_bus_stops", kwargs={"bus_id": str(self.bus.id)}),
            {
                "route_id": str(self.route.id),
                "stops": [
                    {
                        "name": "Satellite Bus Stand",
                        "sequence_order": 1,
                        "expected_reaching_time": "08:30:00",
                    },
                    {
                        "name": "Mandya",
                        "sequence_order": 2,
                        "expected_reaching_time": "10:00:00",
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(create_response.status_code, status.HTTP_200_OK)
        self.assertEqual(create_response.data["count"], 2)

        stop = Stop.objects.get(bus=self.bus, sequence_order=1)
        status_response = self.client.patch(
            reverse("owner_stop_status", kwargs={"stop_id": str(stop.id)}),
            {"status": "reached"},
            format="json",
        )

        self.assertEqual(status_response.status_code, status.HTTP_200_OK)
        stop.refresh_from_db()
        self.assertEqual(stop.status, "reached")
        self.assertIsNotNone(stop.actual_reaching_time)

    def test_stop_status_update_sends_location_notifications_to_booked_users(self):
        passenger = self.create_user("route-passenger", "route-passenger@example.com")
        self.schedule.departure_time = timezone.now() - timedelta(minutes=30)
        self.schedule.arrival_time = timezone.now() + timedelta(hours=3)
        self.schedule.save(update_fields=["departure_time", "arrival_time"])

        Booking.objects.create(
            user=passenger,
            schedule=self.schedule,
            booking_reference="LIVEBOOK1234567890",
            passenger_name="Route Passenger",
            passenger_email=passenger.email,
            passenger_phone="9222222222",
            seat_numbers=["1A"],
            base_fare=Decimal("350.00"),
            dynamic_price=Decimal("340.00"),
            discount_amount=Decimal("10.00"),
            final_price=Decimal("340.00"),
            booking_status="confirmed",
            payment_status="paid",
            loyalty_points_earned=3,
            pricing_context={"demand_level": "Medium"},
        )

        stop = Stop.objects.create(
            route=self.route,
            bus=self.bus,
            name="Mandya",
            sequence_order=1,
            expected_reaching_time="10:00:00",
        )

        self.client.force_authenticate(self.operator)
        response = self.client.patch(
            reverse("owner_stop_status", kwargs={"stop_id": str(stop.id)}),
            {"status": "reached"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["notified_users"], 1)
        self.assertTrue(
            Notification.objects.filter(
                user=passenger,
                notification_type="location_reminder",
            ).exists()
        )

    def test_operator_can_manage_real_seat_inventory(self):
        self.client.force_authenticate(self.operator)

        response = self.client.post(
            reverse("bus_seats", kwargs={"bus_id": str(self.bus.id)}),
            {
                "seats": [
                    {
                        "seat_number": "1A",
                        "seat_label": "1A",
                        "row_number": 1,
                        "column_number": 1,
                        "is_window": True,
                        "is_pink_seat": True,
                    },
                    {
                        "seat_number": "1B",
                        "seat_label": "1B",
                        "row_number": 1,
                        "column_number": 2,
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["configured_seats"], 2)

        get_response = self.client.get(reverse("bus_seats", kwargs={"bus_id": str(self.bus.id)}))
        self.assertEqual(get_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(get_response.data["seats"]), 2)
        self.assertTrue(any(seat["is_pink_seat"] for seat in get_response.data["seats"]))

    def test_operator_can_create_route_even_if_agency_record_is_missing(self):
        orphan_operator = self.create_user(
            "orphan-operator",
            "orphan-operator@example.com",
            role="bus_owner",
            first_name="Orphan",
        )
        self.client.force_authenticate(orphan_operator)

        response = self.client.post(
            reverse("routes-list"),
            {
                "source": "Kochi",
                "destination": "Kollam",
                "distance": "145.00",
                "duration": "4.00",
                "base_fare": "420.00",
                "frequency": "Daily",
                "departure_time": "08:00:00",
                "arrival_time": "12:00:00",
                "is_active": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        orphan_operator_agency = BusAgency.objects.filter(owner=orphan_operator).first()
        self.assertIsNotNone(orphan_operator_agency)
        created_route = Route.objects.get(id=response.data["id"])
        self.assertEqual(created_route.agency, orphan_operator_agency)

    def test_operator_upcoming_trips_and_demand_forecast_endpoints(self):
        self.client.force_authenticate(self.operator)

        upcoming_response = self.client.get(reverse("owner_upcoming_trips"))
        self.assertEqual(upcoming_response.status_code, status.HTTP_200_OK)
        self.assertEqual(upcoming_response.data["count"], 1)
        self.assertEqual(
            upcoming_response.data["upcoming_trips"][0]["route"]["source"],
            "Bengaluru",
        )

        forecast_response = self.client.get(reverse("owner_demand_forecast"))
        self.assertEqual(forecast_response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(forecast_response.data["routes"]), 1)
        self.assertEqual(
            forecast_response.data["routes"][0]["source"],
            "Bengaluru",
        )

    def test_operator_can_create_and_update_bus_with_per_person_charge(self):
        self.client.force_authenticate(self.operator)

        create_response = self.client.post(
            reverse("bus_management"),
            {
                "route_id": str(self.route.id),
                "busNumber": "KA-09-OP-3003",
                "busType": "volvo",
                "totalSeats": 36,
                "perPersonCharge": "499.00",
                "comfortLevel": 4,
                "amenities": "WiFi, Charging, Water",
            },
            format="multipart",
        )

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_response.data["per_person_charge"], "499.00")

        created_bus = Bus.objects.get(bus_number="KA-09-OP-3003")
        self.assertEqual(created_bus.per_person_charge, Decimal("499.00"))

        update_response = self.client.put(
            reverse("bus_detail", kwargs={"bus_id": str(created_bus.id)}),
            {
                "perPersonCharge": "525.00",
            },
            format="multipart",
        )

        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        created_bus.refresh_from_db()
        self.assertEqual(created_bus.per_person_charge, Decimal("525.00"))

    def test_created_owner_bus_is_searchable_on_public_route_search(self):
        self.client.force_authenticate(self.operator)
        departure_dt = timezone.localtime() + timedelta(hours=2)
        arrival_dt = departure_dt + timedelta(hours=4)
        self.route.departure_time = departure_dt.time().replace(second=0, microsecond=0)
        self.route.arrival_time = arrival_dt.time().replace(second=0, microsecond=0)
        self.route.frequency = "Daily"
        self.route.save(update_fields=["departure_time", "arrival_time", "frequency"])

        create_response = self.client.post(
            reverse("bus_management"),
            {
                "route_id": str(self.route.id),
                "busNumber": "KA-09-OP-4004",
                "busType": "ac_seater",
                "totalSeats": 40,
                "perPersonCharge": "410.00",
                "comfortLevel": 3,
            },
            format="multipart",
        )

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        created_bus = Bus.objects.get(bus_number="KA-09-OP-4004")
        self.assertTrue(
            BusSchedule.objects.filter(bus=created_bus, is_active=True).exists()
        )

        self.client.force_authenticate(user=None)
        search_response = self.client.post(
            reverse("search_buses"),
            {
                "source": "Bengaluru",
                "destination": "Mysuru",
                "travel_date": timezone.localdate().isoformat(),
                "passengers": 1,
            },
            format="json",
        )

        self.assertEqual(search_response.status_code, status.HTTP_200_OK)
        returned_bus_numbers = {
            item["bus"]["bus_number"] for item in search_response.data["buses"]
        }
        self.assertIn("KA-09-OP-4004", returned_bus_numbers)

    def test_owner_bookings_endpoint_lists_passenger_bookings_for_operator_bus(self):
        passenger = self.create_user("operator-trip-user", "operator-trip-user@example.com")
        booking = Booking.objects.create(
            user=passenger,
            schedule=self.schedule,
            booking_reference="OPBOOK123456789",
            passenger_name="Operator Trip User",
            passenger_email=passenger.email,
            passenger_phone="9111111111",
            seat_numbers=["1A"],
            base_fare=Decimal("350.00"),
            dynamic_price=Decimal("350.00"),
            final_price=Decimal("350.00"),
            booking_status="confirmed",
            payment_status="paid",
            pricing_context={"final_price": 350.0},
        )

        self.client.force_authenticate(self.operator)
        response = self.client.get(reverse("owner_bookings"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        returned_ids = {item["id"] for item in response.data["bookings"]}
        self.assertIn(str(booking.id), returned_ids)

    def test_owner_portal_page_requires_operator_and_renders_for_owner(self):
        anonymous_response = self.client.get(reverse("owner_portal_page", args=["buses"]))
        self.assertEqual(anonymous_response.status_code, status.HTTP_302_FOUND)
        self.assertIn(reverse("login_page"), anonymous_response.url)

        self.client.login(username="operator", password="pass12345")
        owner_response = self.client.get(reverse("owner_portal_page", args=["buses"]))
        self.assertEqual(owner_response.status_code, status.HTTP_200_OK)
        self.assertContains(owner_response, "Bus Management")


class AdminApiTests(BaseApiTestCase):
    def setUp(self):
        self.admin = self.create_user("admin", "admin@example.com", role="admin")
        self.user = self.create_user("managed-user", "managed-user@example.com")
        self.operator = self.create_user("managed-operator", "managed-operator@example.com", role="bus_owner")
        self.alert = FraudAlert.objects.create(
            user=self.user,
            alert_type="suspicious_pattern",
            severity="medium",
            risk_score=Decimal("64.00"),
            description="Repeated suspicious booking behaviour",
        )

    def test_admin_can_list_and_update_users(self):
        self.client.force_authenticate(self.admin)

        list_response = self.client.get(reverse("admin_users"))
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(list_response.data["count"], 1)

        patch_response = self.client.patch(
            reverse("admin_user_detail", kwargs={"user_id": str(self.user.id)}),
            {"role": "bus_owner", "membership_type": "gold", "is_verified": True},
            format="json",
        )

        self.assertEqual(patch_response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.role, "bus_owner")
        self.assertEqual(self.user.membership_type, "gold")
        self.assertTrue(self.user.is_verified)

    def test_admin_can_list_and_resolve_fraud_alerts(self):
        self.client.force_authenticate(self.admin)

        alerts_response = self.client.get(reverse("admin_fraud_alerts"))
        self.assertEqual(alerts_response.status_code, status.HTTP_200_OK)
        self.assertEqual(alerts_response.data["count"], 1)

        resolve_response = self.client.post(
            reverse("admin_fraud_alert_resolve", kwargs={"alert_id": str(self.alert.id)}),
            {"resolution_notes": "Reviewed and closed"},
            format="json",
        )

        self.assertEqual(resolve_response.status_code, status.HTTP_200_OK)
        self.alert.refresh_from_db()
        self.assertTrue(self.alert.is_resolved)
        self.assertEqual(self.alert.resolution_notes, "Reviewed and closed")

    def test_admin_notifications_endpoint_supports_broadcast_and_listing(self):
        self.client.force_authenticate(self.admin)

        create_response = self.client.post(
            reverse("admin_notifications"),
            {
                "audience": "passengers",
                "notification_type": "system_update",
                "title": "Service update",
                "message": "Night services are running on time.",
            },
            format="json",
        )

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_response.data["message"], "Notification broadcast sent successfully")
        self.assertEqual(create_response.data["recipients"], 1)
        self.assertTrue(
            Notification.objects.filter(
                user=self.user,
                title="Service update",
                notification_type="system_update",
            ).exists()
        )
        self.assertFalse(
            Notification.objects.filter(
                user=self.operator,
                title="Service update",
            ).exists()
        )

        list_response = self.client.get(reverse("admin_notifications"))
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(list_response.data["count"], 1)

    def test_admin_reports_endpoint_returns_report_payload(self):
        self.client.force_authenticate(self.admin)

        response = self.client.get(reverse("admin_reports"), {"period": "monthly"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["period"], "monthly")
        self.assertIn("summary", response.data)
        self.assertIn("executive_summary", response.data)
        self.assertIn("financials", response.data)
        self.assertIn("route_inventory", response.data)
        self.assertIn("ai_insights", response.data)
        self.assertIn("operational_metrics", response.data)
        self.assertIn("series", response.data)
        self.assertIn("top_routes", response.data)
        self.assertIn("route_details", response.data)

    def test_admin_portal_pages_require_auth_and_render_for_admin(self):
        anonymous_response = self.client.get(reverse("admin_portal_users"))
        self.assertEqual(anonymous_response.status_code, status.HTTP_302_FOUND)
        self.assertIn(reverse("login_page"), anonymous_response.url)

        self.client.login(username="admin", password="pass12345")
        dashboard_response = self.client.get(reverse("admin_portal"))
        users_response = self.client.get(reverse("admin_portal_users"))
        membership_response = self.client.get(reverse("admin_portal_membership"))
        reports_response = self.client.get(reverse("admin_portal_reports"))

        self.assertEqual(dashboard_response.status_code, status.HTTP_200_OK)
        self.assertContains(dashboard_response, "Admin Dashboard")
        self.assertEqual(users_response.status_code, status.HTTP_200_OK)
        self.assertContains(users_response, "User Management")
        self.assertEqual(membership_response.status_code, status.HTTP_200_OK)
        self.assertContains(membership_response, "Loyalty and membership management")
        self.assertEqual(reports_response.status_code, status.HTTP_200_OK)
        self.assertContains(reports_response, "Generate platform reports")
        self.assertContains(reports_response, "Executive reporting hub")

    def test_ml_dashboard_requires_admin(self):
        self.client.force_authenticate(self.user)

        response = self.client.get(reverse("ml_dashboard"))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class PricingEngineTests(BaseApiTestCase):
    def setUp(self):
        self.user = self.create_user("pricing-user", "pricing-user@example.com")
        self.owner = self.create_user(
            "pricing-owner",
            "pricing-owner@example.com",
            role="bus_owner",
        )
        self.agency = BusAgency.objects.create(
            name="Pricing Agency",
            owner=self.owner,
            contact_email="pricing-agency@example.com",
            contact_phone="9999999998",
            address="Pricing Address",
        )
        self.route = Route.objects.create(
            source="Kochi",
            destination="Bangalore",
            agency=self.agency,
            distance=Decimal("560.00"),
            duration=Decimal("9.50"),
            base_fare=Decimal("900.00"),
        )
        self.bus = Bus.objects.create(
            agency=self.agency,
            route=self.route,
            bus_number="KL-07-PR-9901",
            bus_type="ac_sleeper",
            total_seats=40,
            amenities=["WiFi", "Charging"],
        )
        self.service = DynamicPricingService()

    @patch("services.pricing_service.calendar_service.get_travel_day_context")
    def test_pricing_features_include_calendar_api_holiday_signal(
        self,
        mock_get_travel_day_context,
    ):
        mock_get_travel_day_context.return_value = {
            "is_holiday": True,
            "holiday_names": ["Founders Day"],
            "is_festival_day": False,
            "festival_names": [],
            "festival_multiplier": 0.0,
            "is_special_day": True,
            "special_names": ["Founders Day"],
            "special_day_multiplier": 0.11,
            "source": "calendar_api",
        }
        holiday_schedule = BusSchedule.objects.create(
            bus=self.bus,
            departure_time=timezone.make_aware(datetime(2026, 7, 7, 21, 0)),
            arrival_time=timezone.make_aware(datetime(2026, 7, 8, 6, 30)),
            available_seats=28,
            base_price=Decimal("900.00"),
        )

        features = self.service._prepare_pricing_features(
            holiday_schedule,
            self.bus,
            self.route,
            occupancy_rate=40.0,
            user=self.user,
            pricing_context={"requested_seats": 2},
        )

        self.assertTrue(features["is_special_day"])
        self.assertEqual(features["special_day_name"], "Founders Day")
        self.assertEqual(features["special_day_multiplier"], 0.11)

    def test_pricing_features_capture_festival_special_day_and_group_booking(self):
        christmas_schedule = BusSchedule.objects.create(
            bus=self.bus,
            departure_time=timezone.make_aware(datetime(2026, 12, 25, 21, 0)),
            arrival_time=timezone.make_aware(datetime(2026, 12, 26, 6, 30)),
            available_seats=28,
            base_price=Decimal("900.00"),
        )
        new_year_schedule = BusSchedule.objects.create(
            bus=self.bus,
            departure_time=timezone.make_aware(datetime(2026, 12, 31, 20, 0)),
            arrival_time=timezone.make_aware(datetime(2027, 1, 1, 6, 0)),
            available_seats=30,
            base_price=Decimal("900.00"),
        )

        christmas_features = self.service._prepare_pricing_features(
            christmas_schedule,
            self.bus,
            self.route,
            occupancy_rate=30.0,
            user=self.user,
            pricing_context={"requested_seats": 4},
        )
        new_year_features = self.service._prepare_pricing_features(
            new_year_schedule,
            self.bus,
            self.route,
            occupancy_rate=25.0,
            user=self.user,
            pricing_context={"requested_seats": 5},
        )

        self.assertTrue(christmas_features["is_festival_day"])
        self.assertIn("Christmas", christmas_features["festival_name"])
        self.assertGreater(christmas_features["festival_multiplier"], 0)
        self.assertTrue(christmas_features["is_group_booking"])
        self.assertEqual(christmas_features["group_booking_size"], 4)

        self.assertTrue(new_year_features["is_special_day"])
        self.assertIn("New Year", new_year_features["special_day_name"])
        self.assertGreater(new_year_features["special_day_multiplier"], 0)
        self.assertEqual(new_year_features["requested_seats"], 5)

    def test_dynamic_pricing_increases_for_festival_special_and_group_demand(self):
        loader = MLModelLoader()
        baseline_features = {
            "occupancy_rate": 0.45,
            "is_weekend": 0,
            "is_peak_season": 0,
            "is_festival_day": 0,
            "festival_multiplier": 0.0,
            "is_special_day": 0,
            "special_day_multiplier": 0.0,
            "is_group_booking": 0,
            "group_booking_size": 1,
            "group_booking_multiplier": 0.0,
            "route_demand_multiplier": 0.0,
        }
        premium_features = {
            **baseline_features,
            "is_festival_day": 1,
            "festival_multiplier": 0.14,
            "festival_name": "Christmas Travel Rush",
            "is_special_day": 1,
            "special_day_multiplier": 0.12,
            "special_day_name": "New Year Travel Rush",
            "is_group_booking": 1,
            "group_booking_size": 5,
            "group_booking_multiplier": 0.08,
            "route_demand_multiplier": 0.05,
        }
        travel_day = datetime(2026, 12, 31).date()

        baseline_price = loader._apply_dynamic_pricing(
            1000.0,
            baseline_features,
            {"demand_ratio": 1.0},
            travel_day,
        )
        premium_price = loader._apply_dynamic_pricing(
            1000.0,
            premium_features,
            {"demand_ratio": 1.0},
            travel_day,
        )

        self.assertGreater(premium_price, baseline_price)

    @patch("services.pricing_service.timezone.localdate", return_value=date(2026, 12, 25))
    @patch("services.pricing_service.ml_loader.predict_price")
    def test_calculate_dynamic_price_enforces_visible_festival_premium_over_base_fare(
        self,
        mock_predict_price,
        mock_localdate,
    ):
        christmas_schedule = BusSchedule.objects.create(
            bus=self.bus,
            departure_time=timezone.make_aware(datetime(2026, 12, 25, 21, 0)),
            arrival_time=timezone.make_aware(datetime(2026, 12, 26, 6, 30)),
            available_seats=30,
            base_price=Decimal("900.00"),
        )
        mock_predict_price.return_value = {
            "predicted_price": 640.0,
            "final_price": 720.0,
            "confidence": 0.92,
            "demand_level": "High",
            "discount_applied": {"discounts": [], "total_discount": 0.0, "final_price": 720.0},
        }

        result = self.service.calculate_dynamic_price(str(christmas_schedule.id), self.user)

        self.assertGreater(result["final_price"], float(christmas_schedule.base_price))
        self.assertTrue(
            any(
                "festival pricing" in str(item["type"]).lower()
                for item in result["price_breakdown"]["adjustments"]
            )
        )

    @patch("services.pricing_service.ml_loader.predict_price")
    def test_calculate_dynamic_price_drops_below_base_in_pre_festival_window(
        self,
        mock_predict_price,
    ):
        christmas_schedule = BusSchedule.objects.create(
            bus=self.bus,
            departure_time=timezone.make_aware(datetime(2026, 12, 18, 21, 0)),
            arrival_time=timezone.make_aware(datetime(2026, 12, 19, 6, 30)),
            available_seats=30,
            base_price=Decimal("900.00"),
        )
        mock_predict_price.return_value = {
            "predicted_price": 940.0,
            "final_price": 980.0,
            "confidence": 0.92,
            "demand_level": "High",
            "discount_applied": {"discounts": [], "total_discount": 0.0, "final_price": 980.0},
        }

        result = self.service.calculate_dynamic_price(str(christmas_schedule.id), self.user)

        self.assertLess(result["final_price"], float(christmas_schedule.base_price))
        self.assertTrue(
            any(
                "early" in str(item["type"]).lower()
                and "festival" in str(item["type"]).lower()
                for item in result["price_breakdown"]["adjustments"]
            )
        )

    def test_public_search_shows_discounted_price_in_pre_festival_window(
        self,
    ):
        holiday_route = Route.objects.create(
            source="Kollam",
            destination="Kottayam",
            agency=self.agency,
            distance=Decimal("120.00"),
            duration=Decimal("2.00"),
            base_fare=Decimal("250.00"),
            departure_time=datetime(2026, 4, 8, 1, 0).time(),
            arrival_time=datetime(2026, 4, 8, 3, 0).time(),
            frequency="Daily",
        )
        holiday_bus = Bus.objects.create(
            agency=self.agency,
            route=holiday_route,
            bus_number="KL-04-567-87",
            bus_type="volvo",
            total_seats=45,
            per_person_charge=Decimal("250.00"),
            amenities=["wifi", "charging", "water", "blankets"],
        )
        BusSchedule.objects.create(
            bus=holiday_bus,
            departure_time=timezone.make_aware(datetime(2026, 4, 8, 1, 0)),
            arrival_time=timezone.make_aware(datetime(2026, 4, 8, 3, 0)),
            available_seats=45,
            base_price=Decimal("250.00"),
            is_active=True,
        )

        response = self.client.post(
            reverse("search_buses"),
            {
                "source": "Kollam",
                "destination": "Kottayam",
                "travel_date": "2026-04-08",
                "passengers": 1,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["buses"])
        first_bus = response.data["buses"][0]
        self.assertLess(first_bus["current_price"], float(first_bus["base_price"]))
        self.assertEqual(first_bus["pricing_preview"]["travel_event_type"], "festival")
