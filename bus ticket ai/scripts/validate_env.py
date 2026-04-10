#!/usr/bin/env python
"""
Environment validation script for Bus Ticket AI
"""

import sys
import os
import django
from pathlib import Path
import importlib.util


def check_python_version():
    """Check Python version"""
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 8):
        print(
            f" Python {version.major}.{version.minor} detected. Python 3.8+ required."
        )
        return False
    print(f" Python {version.major}.{version.minor}.{version.micro} detected.")
    return True


def check_django():
    """Check Django installation"""
    try:
        import django

        print(f" Django {django.get_version()} installed.")
        return True
    except ImportError:
        print(" Django not installed.")
        return False


def check_django_settings():
    """Check Django settings"""
    try:
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "bus_ticket_ai.settings")
        django.setup()
        print(" Django settings loaded successfully.")
        return True
    except Exception as e:
        print(f" Django settings failed to load: {e}")
        return False


def check_database():
    """Check database connection"""
    try:
        from django.db import connection

        cursor = connection.cursor()
        cursor.execute("SELECT 1")
        print(" Database connection successful.")
        return True
    except Exception as e:
        print(f" Database connection failed: {e}")
        return False


def check_ml_models():
    """Check ML model files"""
    model_dir = Path("ml-models")
    if not model_dir.exists():
        print(" ML models directory not found.")
        return False

    required_models = ["bus_price_prediction_model.pkl", "fraud_detection_model.pkl"]

    missing_models = []
    for model_file in required_models:
        if not (model_dir / model_file).exists():
            missing_models.append(model_file)

    if missing_models:
        print(f" Missing ML models: {', '.join(missing_models)}")
        return False

    # Try to load models
    try:
        import joblib

        price_model = joblib.load(model_dir / "bus_price_prediction_model.pkl")
        fraud_model = joblib.load(model_dir / "fraud_detection_model.pkl")
        print(" ML models loaded successfully.")
        return True
    except Exception as e:
        print(f" Failed to load ML models: {e}")
        return False


def check_dataset():
    """Check dataset file"""
    dataset_file = Path("datasets/indian_bus_fare_dataset.csv")
    if not dataset_file.exists():
        print(" Dataset file not found.")
        return False

    # Try to read dataset
    try:
        import pandas as pd

        df = pd.read_csv(dataset_file)
        print(f" Dataset loaded successfully ({len(df)} rows).")
        return True
    except Exception as e:
        print(f" Failed to load dataset: {e}")
        return False


def check_required_packages():
    """Check required packages"""
    required_packages = [
        "django",
        "djangorestframework",
        "pandas",
        "numpy",
        "scikit-learn",
        "joblib",
        "matplotlib",
        "seaborn",
    ]

    missing_packages = []
    for package in required_packages:
        try:
            importlib.import_module(package)
        except ImportError:
            missing_packages.append(package)

    if missing_packages:
        print(f" Missing packages: {', '.join(missing_packages)}")
        return False

    print(f" All required packages installed.")
    return True


def check_project_structure():
    """Check project structure"""
    required_dirs = ["backend", "frontend", "ml-models", "datasets"]

    missing_dirs = []
    for dir_name in required_dirs:
        if not Path(dir_name).exists():
            missing_dirs.append(dir_name)

    if missing_dirs:
        print(f" Missing directories: {', '.join(missing_dirs)}")
        return False

    print(" Project structure is correct.")
    return True


def check_backend_models():
    """Check backend models"""
    try:
        from core.models import User, BusAgency, Route, Bus, BusSchedule, Booking

        print(" Backend models imported successfully.")
        return True
    except Exception as e:
        print(f" Failed to import backend models: {e}")
        return False


def check_api_endpoints():
    """Check API endpoints"""
    try:
        from api.urls import urlpatterns

        print(f" API endpoints configured ({len(urlpatterns)} patterns).")
        return True
    except Exception as e:
        print(f" Failed to load API endpoints: {e}")
        return False


def check_services():
    """Check service modules"""
    try:
        from services.ml_service import ml_loader
        from services.pricing_service import DynamicPricingService
        from services.fraud_service import FraudDetectionService

        print(" All service modules imported successfully.")
        return True
    except Exception as e:
        print(f" Failed to import service modules: {e}")
        return False


def check_static_files():
    """Check static files"""
    frontend_dir = Path("frontend")
    required_files = [
        "index.html",
        "search.html",
        "dashboard.html",
        "admin.html",
        "css/styles.css",
    ]

    missing_files = []
    for file_name in required_files:
        if not (frontend_dir / file_name).exists():
            missing_files.append(file_name)

    if missing_files:
        print(f" Missing frontend files: {', '.join(missing_files)}")
        return False

    print(" Frontend files are present.")
    return True


def check_configuration():
    """Check configuration files"""
    config_files = [".env", "requirements.txt", "setup_project.py"]

    missing_files = []
    for file_name in config_files:
        if not Path(file_name).exists():
            missing_files.append(file_name)

    if missing_files:
        print(f" Missing configuration files: {', '.join(missing_files)}")
        return False

    print(" Configuration files are present.")
    return True


def main():
    """Run all validation checks"""
    print(" Validating Bus Ticket AI Environment...")
    print("=" * 50)

    checks = [
        ("Python Version", check_python_version),
        ("Required Packages", check_required_packages),
        ("Project Structure", check_project_structure),
        ("Configuration Files", check_configuration),
        ("Django Installation", check_django),
        ("Django Settings", check_django_settings),
        ("Database Connection", check_database),
        ("Backend Models", check_backend_models),
        ("API Endpoints", check_api_endpoints),
        ("Service Modules", check_services),
        ("Dataset", check_dataset),
        ("ML Models", check_ml_models),
        ("Frontend Files", check_static_files),
    ]

    passed = 0
    total = len(checks)

    for name, check_func in checks:
        print(f"Checking {name}...")
        try:
            if check_func():
                passed += 1
            print()
        except Exception as e:
            print(f" Error checking {name}: {e}")
            print()

    print("=" * 50)
    print(f" Validation Results: {passed}/{total} checks passed.")

    if passed == total:
        print(" Environment is ready!")
        print("\n Next steps:")
        print("1. Activate virtual environment")
        print("2. Start backend: cd backend && python manage.py runserver")
        print("3. Start frontend: cd frontend && python -m http.server 3000")
        print("4. Open browser: http://localhost:3000")
        return True
    else:
        print(" Some issues found. Please fix them before running the application.")
        print("\n Common fixes:")
        print("- Run: pip install -r requirements.txt")
        print("- Run: cd backend && python manage.py migrate")
        print("- Run: python setup_project.py")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
