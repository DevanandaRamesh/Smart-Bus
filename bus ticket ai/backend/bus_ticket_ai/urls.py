"""Django Bus Ticket AI Project URL Configuration"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_http_methods
from django.views.generic import TemplateView
from django.views.static import serve
from django.views.decorators.csrf import ensure_csrf_cookie
from api.views import (
    index_view,
    login_view,
    register_view,
    search_view,
    dashboard_view,
    passenger_portal_view,
)
import os

# Add frontend directory to static files
FRONTEND_DIR = os.path.join(settings.BASE_DIR.parent, "frontend")


@require_http_methods(["GET"])
def health_check(request):
    """Bus Ticket AI System Status - Shows system health and key metrics"""
    try:
        # Check ML models
        ml_status = "not_loaded"
        try:
            from services.ml_service import ml_loader
            ml_loader.load_models()
            ml_status = (
                "loaded"
                if (ml_loader.price_model and ml_loader.demand_model and ml_loader.fraud_model)
                else "not_loaded"
            )
        except:
            pass

        # Check database
        db_status = "connected"
        try:
            from django.db import connection

            cursor = connection.cursor()
            cursor.execute("SELECT 1")
        except:
            db_status = "disconnected"

        # Get basic stats (handle missing tables gracefully)
        metrics = {"users": 0, "agencies": 0, "routes": 0, "buses": 0}
        try:
            from core.models import User, BusAgency, Route, Bus

            metrics["users"] = User.objects.count()
            metrics["agencies"] = BusAgency.objects.count()
            metrics["routes"] = Route.objects.count()
            metrics["buses"] = Bus.objects.count()
        except:
            pass  # Tables don't exist yet

        return JsonResponse(
            {
                "status": "healthy",
                "service": "bus-ticket-ai",
                "version": "1.0.0",
                "system": {
                    "ml_models": ml_status,
                    "database": db_status,
                    "features": {
                        "dynamic_pricing": "active"
                        if ml_status == "loaded"
                        else "inactive",
                        "fraud_detection": "active"
                        if ml_status == "loaded"
                        else "inactive",
                        "real_time_api": "active",
                    },
                },
                "metrics": metrics,
                "endpoints": {
                    "frontend": "/",
                    "api": "/api/",
                    "admin": "/admin/",
                    "search": "/api/search/buses/",
                    "pricing": "/api/pricing/calculate/",
                },
                "description": "Bus Ticket AI - Dynamic Pricing System with ML",
            }
        )
    except Exception as e:
        return JsonResponse(
            {"status": "unhealthy", "error": str(e), "service": "bus-ticket-ai"},
            status=500,
        )


@ensure_csrf_cookie
def serve_frontend(request):
    """Serve the frontend index.html"""
    frontend_path = os.path.join(settings.BASE_DIR.parent, "frontend", "index.html")
    try:
        with open(frontend_path, "r", encoding="utf-8") as f:
            content = f.read()
        return HttpResponse(content, content_type="text/html")
    except FileNotFoundError:
        return JsonResponse({"error": "Frontend not found"}, status=404)


@ensure_csrf_cookie
def serve_pages(request, page_name):
    """Serve other frontend HTML pages"""
    # Sanitize page_name to prevent directory traversal
    page_name = os.path.basename(page_name)
    file_path = os.path.join(settings.BASE_DIR.parent, "frontend", f"{page_name}.html")
    
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
        return HttpResponse(content, content_type="text/html")
    except FileNotFoundError:
        return JsonResponse({"error": "Page not found"}, status=404)


@ensure_csrf_cookie
def serve_admin_pages(request, page_name):
    """Serve admin portal HTML pages from frontend/admin/"""
    page_name = os.path.basename(page_name)
    file_path = os.path.join(settings.BASE_DIR.parent, "frontend", "admin", f"{page_name}.html")

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
        return HttpResponse(content, content_type="text/html")
    except FileNotFoundError:
        return JsonResponse({"error": "Admin page not found"}, status=404)


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("api.urls")),
    path("system-status/", health_check, name="system_status"),
    path("health/", health_check, name="health_check"),
    path("", index_view, name="frontend_index"),
    path("login.html", login_view, name="login_page"),
    path("register.html", register_view, name="register_page"),
    path("search.html", search_view, name="search_page"),
    path("dashboard.html", dashboard_view, name="dashboard_page"),
    path("payment/", passenger_portal_view, {"page_slug": "payment"}, name="passenger_payment"),
    path("payment.html", passenger_portal_view, {"page_slug": "payment"}, name="passenger_payment_html"),
    path("admin-portal/<str:page_name>.html", serve_admin_pages, name="serve_admin_pages"),
    path("<str:page_name>.html", serve_pages, name="serve_pages"),
]

if settings.DEBUG:
    try:
        urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    except Exception:
        pass

# Custom error handlers
handler404 = "api.views.handler404"
handler500 = "api.views.handler500"
