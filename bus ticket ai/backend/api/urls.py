from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from . import views_ml
from . import ml_dashboard_views
from . import women_safety_views

# Create router for ViewSets
router = DefaultRouter()
router.register(r"auth", views.AuthViewSet, basename="auth")
router.register(r"booking", views.BookingViewSet, basename="booking")
router.register(r"pricing", views.PricingViewSet, basename="pricing")
router.register(r"search", views.SearchViewSet, basename="search")
router.register(r"admin", views.AdminViewSet, basename="admin")
router.register(r"routes", views.RouteViewSet, basename="routes")
router.register(r"peak-days", views.PeakDayViewSet, basename="peak-days")
router.register(r"pricing-rules", views.PricingRuleViewSet, basename="pricing-rules")


urlpatterns = [
    # Auth endpoints
    path("auth/login/", views.LoginView.as_view(), name="login"),
    path("auth/register/", views.RegisterView.as_view(), name="register"),
    path("auth/logout/", views.LogoutView.as_view(), name="logout"),
    path("auth/refresh/", views.RefreshTokenView.as_view(), name="token_refresh"),
    path("auth/profile/", views.ProfileUpdateView.as_view(), name="profile_update"),
    
    # Booking endpoints
    path("booking/create/", views.CreateBookingView.as_view(), name="create_booking"),
    path("booking/<uuid:booking_id>/", views.BookingDetailView.as_view(), name="booking_detail"),
    path("booking/<uuid:booking_id>/cancel/", views.BookingCancelView.as_view(), name="cancel_booking"),
    path("booking/upcoming/", views.UpcomingTripsView.as_view(), name="upcoming_trips"),
    
    # Search endpoints
    path("search/buses/", views.SearchBusesView.as_view(), name="search_buses"),
    path("search/buses/ml/", views_ml.search_buses_ml, name="search_buses_ml"),
    path("search/places/", views.PlaceOptionsView.as_view(), name="search_places"),
    
    # Pricing endpoints
    path("pricing/calculate/", views.CalculatePriceView.as_view(), name="calculate_price"),
    path("get-price/", views.GetPriceView.as_view(), name="get_price"),
    
    # User / Generic endpoints
    path("user/stats/", views.UserStatsView.as_view(), name="user_stats"),
    path("membership/", views.MembershipView.as_view(), name="membership"),
    path("loyalty/", views.LoyaltyPointsView.as_view(), name="loyalty_points"),
    path("schedule/<uuid:schedule_id>/", views.ScheduleDetailView.as_view(), name="schedule_detail"),
    
    # Bus Management URLs
    path("buses/", views.BusManagementView.as_view(), name="bus_management"),
    path("buses/<str:bus_id>/", views.BusDetailView.as_view(), name="bus_detail"),
    path("buses/<str:bus_id>/seats/", views.BusSeatAvailabilityView.as_view(), name="bus_seats"),
    path("owner/buses/<str:bus_id>/stops/", views.BusStopManagementView.as_view(), name="owner_bus_stops"),
    path("owner/stops/<uuid:stop_id>/status/", views.StopStatusUpdateView.as_view(), name="owner_stop_status"),
    
    # Owner endpoints
    path("owner/bookings/", views.OwnerBookingsView.as_view(), name="owner_bookings"),
    path("owner/upcoming-trips/", views.OwnerUpcomingTripsView.as_view(), name="owner_upcoming_trips"),
    path("owner/demand-forecast/", views.OwnerDemandForecastView.as_view(), name="owner_demand_forecast"),
    path("owner/stats/", views.BusOwnerStatsView.as_view(), name="owner_stats"),
    path("owner/payments/", views.BusOwnerPaymentsView.as_view(), name="owner_payments"),
    
    # Base Utilities
    path("notifications/", views.NotificationListView.as_view(), name="notifications"),
    path("notifications/<uuid:notification_id>/read/", views.MarkNotificationReadView.as_view(), name="notification_read"),
    path("saved-routes/", views.SavedRoutesView.as_view(), name="saved_routes"),
    path("saved-routes/<uuid:saved_route_id>/", views.SavedRoutesView.as_view(), name="saved_route_detail"),
    path("favorite-buses/", views.FavoriteBusesView.as_view(), name="favorite_buses"),
    path("fraud/check/", views.FraudCheckView.as_view(), name="fraud_check"),
    path("admin/users/", views.AdminUserManagementView.as_view(), name="admin_users"),
    path("admin/users/<uuid:user_id>/", views.AdminUserManagementView.as_view(), name="admin_user_detail"),
    path("admin/notifications/", views.AdminNotificationsView.as_view(), name="admin_notifications"),
    path("admin/fraud-alerts/", views.AdminFraudAlertsView.as_view(), name="admin_fraud_alerts"),
    path("admin/fraud-alerts/<uuid:alert_id>/resolve/", views.AdminFraudAlertResolveView.as_view(), name="admin_fraud_alert_resolve"),
    path("admin/reports/", views.AdminReportsView.as_view(), name="admin_reports"),
    
    # ML Dashboard URLs
    path("ml/dashboard/", ml_dashboard_views.ml_dashboard, name="ml_dashboard"),
    path("ml/trigger-retraining/", ml_dashboard_views.trigger_retraining, name="ml_trigger_retraining"),
    path("ml/performance/", ml_dashboard_views.model_performance, name="ml_performance"),
    path("ml/test-models/", ml_dashboard_views.test_models, name="ml_test_models"),
    path("ml/insights/", ml_dashboard_views.ml_insights, name="ml_insights"),
    
    # Women's Safety URLs
    path("women-safety/", women_safety_views.women_safety_dashboard, name="women_safety_dashboard"),
    path("women-safety/dashboard/", women_safety_views.women_safety_dashboard, name="women_safety_dashboard"),
    path("women-safety/alerts/", women_safety_views.safety_alerts_list, name="safety_alerts_list"),
    path("women-safety/create-alert/", women_safety_views.create_safety_alert, name="create_safety_alert"),
    path("women-safety/resources/", women_safety_views.safety_resources, name="safety_resources"),
    path("women-safety/emergency-sos/", women_safety_views.emergency_sos, name="emergency_sos"),
    path("women-safety/tips/", women_safety_views.safety_tips, name="safety_tips"),

    # Router Includes - Must be at bottom to not shadow specific string routes
    path("", include(router.urls)),
]
