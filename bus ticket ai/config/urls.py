"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.http import HttpResponse
from django.shortcuts import render
from api.views import (
    index_view,
    login_view,
    register_view,
    search_view,
    dashboard_view,
    admin_portal_view,
    admin_page_view,
    passenger_portal_view,
    passenger_bus_detail_view,
    owner_portal_view,
)
from backend.api.women_safety_views import women_safety_view
import os


def serve_pages(request, page_name):
    """Serve other frontend HTML pages"""
    # Sanitize page_name to prevent directory traversal
    page_name = os.path.basename(page_name)
    file_path = os.path.join(settings.BASE_DIR, "frontend", f"{page_name}.html")

    try:
        if not os.path.exists(file_path):
            raise FileNotFoundError
        return render(request, f"{page_name}.html")
    except FileNotFoundError:
        return HttpResponse("Page not found", status=404)


urlpatterns = [
    path("api/", include("api.urls")),
    path("", index_view, name="home"),
    # Admin Portal routes
    path("admin.html", admin_portal_view, {"page_slug": "dashboard"}, name="admin_portal"),
    path("admin/dashboard/", admin_portal_view, {"page_slug": "dashboard"}, name="admin_portal_dashboard"),
    path("admin/users/", admin_portal_view, {"page_slug": "users"}, name="admin_portal_users"),
    path("admin/operators/", admin_portal_view, {"page_slug": "operators"}, name="admin_portal_operators"),
    path("admin/buses/", admin_portal_view, {"page_slug": "buses"}, name="admin_portal_buses"),
    path("admin/routes/", admin_portal_view, {"page_slug": "routes"}, name="admin_portal_routes"),
    path("admin/bookings/", admin_portal_view, {"page_slug": "bookings"}, name="admin_portal_bookings"),
    path("admin/revenue/", admin_portal_view, {"page_slug": "revenue"}, name="admin_portal_revenue"),
    path("admin/demand-forecast/", admin_portal_view, {"page_slug": "demand-forecast"}, name="admin_portal_demand_forecast"),
    path("admin/pricing/", admin_portal_view, {"page_slug": "pricing"}, name="admin_portal_pricing"),
    path("admin/fraud-detection/", admin_portal_view, {"page_slug": "fraud-detection"}, name="admin_portal_fraud"),
    path("admin/notifications/", admin_portal_view, {"page_slug": "notifications"}, name="admin_portal_notifications"),
    path("admin/membership/", admin_portal_view, {"page_slug": "membership"}, name="admin_portal_membership"),
    path("admin/reports/", admin_portal_view, {"page_slug": "reports"}, name="admin_portal_reports"),
    path("admin/peak-days/", admin_portal_view, {"page_slug": "peak-days"}, name="admin_portal_peak_days"),
    path("admin/pricing-rules/", admin_portal_view, {"page_slug": "pricing-rules"}, name="admin_portal_pricing_rules"),
    path("admin-portal/<str:page_name>.html", admin_page_view, name="admin_pages"),
    path("admin/", admin.site.urls),
    path("index.html", index_view, name="index_page"),
    path("login.html", login_view, name="login_page"),
    path("register.html", register_view, name="register_page"),
    path("dashboard/", passenger_portal_view, {"page_slug": "dashboard"}, name="passenger_dashboard"),
    path("search.html", search_view, name="search_page"),
    path("dashboard.html", dashboard_view, name="dashboard_page"),
    path("search-buses/", passenger_portal_view, {"page_slug": "search-buses"}, name="passenger_search_buses"),
    path("buses/", passenger_portal_view, {"page_slug": "buses"}, name="passenger_bus_listing"),
    path("seat-selection/", passenger_portal_view, {"page_slug": "seat-selection"}, name="passenger_seat_selection"),
    path("payment/", passenger_portal_view, {"page_slug": "payment"}, name="passenger_payment"),
    path("payment.html", passenger_portal_view, {"page_slug": "payment"}, name="passenger_payment_html"),
    path("booking-confirmation/", passenger_portal_view, {"page_slug": "booking-confirmation"}, name="passenger_booking_confirmation"),
    path("upcoming-trips/", passenger_portal_view, {"page_slug": "upcoming-trips"}, name="passenger_upcoming_trips"),
    path("booking-history/", passenger_portal_view, {"page_slug": "booking-history"}, name="passenger_booking_history"),
    path("cancel-booking/", passenger_portal_view, {"page_slug": "cancel-booking"}, name="passenger_cancel_booking"),
    path("saved-routes/", passenger_portal_view, {"page_slug": "saved-routes"}, name="passenger_saved_routes"),
    path("favorite-buses/", passenger_portal_view, {"page_slug": "favorite-buses"}, name="passenger_favorite_buses"),
    path("loyalty/", passenger_portal_view, {"page_slug": "loyalty"}, name="passenger_loyalty"),
    path("membership/", passenger_portal_view, {"page_slug": "membership"}, name="passenger_membership"),
    path("notifications/", passenger_portal_view, {"page_slug": "notifications"}, name="passenger_notifications"),
    path("location-reminder/", passenger_portal_view, {"page_slug": "location-reminder"}, name="passenger_location_reminder"),
    path("profile/", passenger_portal_view, {"page_slug": "profile"}, name="passenger_profile"),
    path("bus/<uuid:schedule_id>/", passenger_bus_detail_view, name="passenger_bus_detail"),
    path("bus-owner-dashboard/", owner_portal_view, {"page_slug": "dashboard"}, name="owner_dashboard"),
    path("bus-owner-dashboard.html", owner_portal_view, {"page_slug": "dashboard"}, name="owner_dashboard_html"),
    path("owner/<slug:page_slug>/", owner_portal_view, name="owner_portal_page"),
    path("women_safety.html", women_safety_view, name="women_safety_page"),
    path("<str:page_name>.html", serve_pages, name="serve_pages"),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATICFILES_DIRS[0])
