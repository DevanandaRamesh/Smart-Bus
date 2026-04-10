import logging

from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.utils import timezone

from .models import (
    Booking,
    BusAgency,
    BusOperator,
    LoyaltyPoints,
    Membership,
    Notification,
    SavedRoute,
    SystemAnalytics,
    User,
)

logger = logging.getLogger(__name__)


def _membership_defaults(plan_type):
    defaults = {
        "regular": {"monthly_price": 0, "discount_percentage": 0, "benefits": []},
        "silver": {
            "monthly_price": 149,
            "discount_percentage": 5,
            "benefits": ["Priority support", "Fare drop alerts"],
        },
        "gold": {
            "monthly_price": 299,
            "discount_percentage": 15,
            "benefits": ["Priority support", "Free cancellation", "Double rewards"],
        },
        "platinum": {
            "monthly_price": 499,
            "discount_percentage": 15,
            "benefits": ["Priority support", "Priority alerts", "VIP support"],
        },
    }
    plan_defaults = defaults.get(plan_type, defaults["regular"])
    return {
        "plan_type": plan_type,
        "monthly_price": plan_defaults["monthly_price"],
        "discount_percentage": plan_defaults["discount_percentage"],
        "benefits": plan_defaults["benefits"],
        "status": "active",
    }


@receiver(post_save, sender=Booking)
def booking_created(sender, instance, created, **kwargs):
    """Handle booking creation events."""
    if not created:
        return

    Notification.objects.create(
        user=instance.user,
        notification_type="booking_confirmation",
        title="Booking Confirmed",
        message=(
            f"Your booking {instance.booking_reference} has been confirmed. "
            f"Total amount: INR {instance.final_price}"
        ),
    )

    pricing_context = instance.pricing_context or {}
    demand_level = str(pricing_context.get("demand_level", "") or "").lower()
    if instance.discount_amount and instance.discount_amount > 0:
        Notification.objects.create(
            user=instance.user,
            notification_type="price_drop",
            title="AI Price Drop Applied",
            message=(
                f"You saved INR {instance.discount_amount} on booking "
                f"{instance.booking_reference}."
            ),
        )

    if demand_level in {"high", "very_high"}:
        Notification.objects.create(
            user=instance.user,
            notification_type="high_demand",
            title="Peak Demand Booking",
            message=(
                "This route is currently in high demand. Your confirmed booking "
                "locks in the current fare."
            ),
        )

    if instance.loyalty_points_earned:
        instance.user.loyalty_points += instance.loyalty_points_earned
        instance.user.save(update_fields=["loyalty_points"])

        LoyaltyPoints.objects.create(
            user=instance.user,
            booking=instance,
            membership=getattr(instance.user, "membership", None),
            transaction_type="earned",
            points=instance.loyalty_points_earned,
            balance_after=instance.user.loyalty_points,
            description=f"Points earned for booking {instance.booking_reference}",
        )

        Notification.objects.create(
            user=instance.user,
            notification_type="loyalty_reward",
            title="Loyalty Points Added",
            message=(
                f"You earned {instance.loyalty_points_earned} loyalty points for "
                f"booking {instance.booking_reference}."
            ),
        )

    if instance.schedule_id and instance.schedule.bus_id:
        route = instance.schedule.bus.route
        SavedRoute.objects.update_or_create(
            user=instance.user,
            source=str(route.source or "").strip().title(),
            destination=str(route.destination or "").strip().title(),
            defaults={
                "route": route,
                "created_from_booking": True,
                "last_used_at": timezone.now(),
            },
        )

    logger.info(
        "Booking %s created for user %s",
        instance.booking_reference,
        instance.user.email,
    )


@receiver(pre_save, sender=Booking)
def update_booking_reference(sender, instance, **kwargs):
    """Generate booking reference if not present."""
    if not instance.booking_reference:
        import uuid

        instance.booking_reference = f"BT{uuid.uuid4().hex[:8].upper()}"


@receiver(post_save, sender=User)
def user_created(sender, instance, created, **kwargs):
    """Create default related records when a user is created."""
    if not created:
        return

    Membership.objects.get_or_create(
        user=instance,
        defaults=_membership_defaults(instance.membership_type),
    )

    if instance.role == "bus_owner":
        BusOperator.objects.get_or_create(
            user=instance,
            defaults={
                "business_name": (
                    f"{instance.first_name} {instance.last_name}".strip()
                    or instance.username
                ),
                "support_email": instance.email or "",
                "support_phone": instance.phone or "",
            },
        )

    Notification.objects.create(
        user=instance,
        notification_type="system_update",
        title="Welcome to Bus Ticket AI",
        message=(
            "Thank you for registering! Start booking your bus tickets with "
            "dynamic pricing."
        ),
    )

    logger.info("New user registered: %s", instance.email)


@receiver(post_save, sender=BusAgency)
def link_operator_to_agency(sender, instance, **kwargs):
    """Ensure the agency is attached to the owning operator profile."""
    if not instance.owner or instance.owner.role != "bus_owner":
        return

    operator, _ = BusOperator.objects.get_or_create(
        user=instance.owner,
        defaults={
            "business_name": (
                f"{instance.owner.first_name} {instance.owner.last_name}".strip()
                or instance.owner.username
            ),
            "support_email": instance.contact_email or instance.owner.email or "",
            "support_phone": instance.contact_phone or instance.owner.phone or "",
            "office_address": instance.address or "",
        },
    )
    operator.agencies.add(instance)


@receiver(post_save, sender=Booking)
def update_analytics_on_booking(sender, instance, created, **kwargs):
    """Update system analytics when a confirmed booking is created."""
    if not created or instance.booking_status != "confirmed":
        return

    today = timezone.now().date()

    analytics, _ = SystemAnalytics.objects.get_or_create(
        date=today,
        defaults={
            "total_bookings": 0,
            "total_revenue": 0,
            "average_fare": 0,
            "occupancy_rate": 0,
            "fraud_attempts": 0,
            "active_users": 0,
        },
    )

    analytics.total_bookings += 1
    analytics.total_revenue += instance.final_price

    if analytics.total_bookings > 0:
        analytics.average_fare = analytics.total_revenue / analytics.total_bookings

    if instance.schedule:
        analytics.occupancy_rate = instance.schedule.occupancy_rate

    analytics.save()

    logger.info(
        "Analytics updated for %s: %s bookings, INR %s revenue",
        today,
        analytics.total_bookings,
        analytics.total_revenue,
    )
