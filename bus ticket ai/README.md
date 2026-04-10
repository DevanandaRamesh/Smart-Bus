# Dynamic Bus Ticket Price Optimization System

AI-powered bus booking platform built with Django, SQLite, HTML/CSS/JavaScript, and a real-data ML pipeline.

## Rules Followed

- Uses only the real dataset stored in `datasets/`
- Does not generate synthetic, dummy, or simulated training records
- Runtime booking, pricing, and analytics use database data plus trained artifacts from the real dataset

## Integrated Modules

- Dynamic pricing engine
- Demand forecasting
- Fraud detection
- Booking and cancellation
- Loyalty points ledger
- Membership system
- Notifications
- Location reminder / live stop updates

## Complete Workflow

1. Bus operators create agencies, routes, buses, seat inventory, schedules, and route stops.
2. The ML retraining pipeline reads `datasets/indian_bus_fare_dataset.csv` and trains:
   - fare prediction
   - demand forecasting
   - anomaly-based fraud detection
3. Passengers search routes and receive live schedule results with AI pricing previews.
4. Schedule details show:
   - current dynamic price
   - occupied seats
   - configured seat map
   - stop list
   - women safety / pink seat info
5. During booking, the backend:
   - validates seat availability
   - calculates dynamic price
   - runs fraud analysis
   - stores pricing context on the booking
   - awards loyalty points using the member plan rules
   - creates booking, price-drop, high-demand, and loyalty notifications
6. During cancellation, the backend:
   - applies membership-aware refund rules
   - restores seat inventory
   - writes a cancellation record
   - reverses earned loyalty points
   - notifies the passenger
7. When operators update stop status in real time, the system sends location reminders / trip updates to booked passengers on the active trip.
8. Admin users can monitor:
   - pricing model health
   - demand analytics
   - fraud alerts
   - user and platform statistics

## Project Structure

- `backend/` Django backend, APIs, models, services, migrations, and tests
- `frontend/` static HTML/CSS/JS pages
- `datasets/` real dataset used by the ML pipeline
- `ml-models/` generated model artifacts and metadata
- `dynamic_pricing_ml_pipeline.py` ML retraining entrypoint

## Dependencies

Install from `requirements.txt`.

Core backend:

- Django 4.2
- Django REST Framework
- SimpleJWT
- django-cors-headers
- Pillow

ML and analytics:

- scikit-learn
- pandas
- numpy
- joblib

Optional packages still listed for broader experimentation:

- xgboost
- lightgbm
- matplotlib
- seaborn
- plotly
- pytest / pytest-django / coverage

## Database Migrations

The project currently uses SQLite by default.

Run migrations:

```powershell
python manage.py migrate
```

Check for pending model changes:

```powershell
python manage.py makemigrations --check --dry-run
```

## Run Commands

### 1. Install dependencies

```powershell
pip install -r requirements.txt
```

### 2. Apply migrations

```powershell
python manage.py migrate
```

### 3. Train or refresh ML artifacts from the real dataset

```powershell
python dynamic_pricing_ml_pipeline.py
```

This command:

- boots Django
- loads the real dataset from `datasets/`
- trains compliant artifacts
- saves metadata and models to `ml-models/`

### 4. Run Django checks

```powershell
python manage.py check
```

### 5. Run tests

```powershell
python manage.py test core api
```

### 6. Start the development server

```powershell
python manage.py runserver
```

## Key API Areas

Passenger APIs:

- `/api/search/buses/`
- `/api/schedule/<schedule_id>/`
- `/api/pricing/calculate/`
- `/api/booking/create/`
- `/api/booking/<booking_id>/cancel/`
- `/api/booking/upcoming/`
- `/api/loyalty/`
- `/api/membership/`
- `/api/notifications/`

Bus operator APIs:

- `/api/buses/`
- `/api/buses/<bus_id>/seats/`
- `/api/owner/buses/<bus_id>/stops/`
- `/api/owner/stops/<stop_id>/status/`
- `/api/owner/bookings/`
- `/api/owner/stats/`

Admin APIs:

- `/api/admin/users/`
- `/api/admin/fraud-alerts/`
- `/api/ml/dashboard/`
- `/api/ml/performance/`
- `/api/ml/trigger-retraining/`

## Notes

- The demand, pricing, and fraud artifacts are lazy-loaded at runtime.
- The booking lifecycle now honors membership rewards and refund policies.
- Location reminders are triggered from real operator stop-status updates, not dummy frontend events.
