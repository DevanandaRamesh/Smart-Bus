# Bus Ticket AI - Setup Instructions

## Quick Start Guide

### 1. Prerequisites
- Python 3.8+ installed
- Git installed
- Modern web browser

### 2. Backend Setup

```bash
# Navigate to project directory
cd "bus ticket ai"

# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run Django migrations
cd backend
python manage.py makemigrations
python manage.py migrate

# Setup initial data
python ../setup_project.py

# Create superuser (if not created by setup)
python manage.py createsuperuser

# Start Django server
python manage.py runserver
```

### 3. Frontend Setup

```bash
# Navigate to frontend directory (in a new terminal)
cd "bus ticket ai/frontend"

# Start a simple HTTP server
# Using Python:
python -m http.server 3000

# Or using Node.js:
npx serve -p 3000

# Or open index.html directly in browser
```

### 4. Access the Application

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000/api
- **Admin Panel**: http://localhost:8000/admin
- **Admin Dashboard**: http://localhost:3000/admin.html

### 5. Login Credentials

**Admin Access:**
- Email: admin@busticketai.com
- Password: admin123

**Test User:**
- Register through the frontend or use existing test accounts

## Project Structure

```
bus ticket ai/
├── backend/                    # Django backend
│   ├── bus_ticket_ai/         # Django project
│   ├── core/                  # Models and admin
│   ├── api/                   # REST API
│   ├── services/              # Business logic
│   └── manage.py              # Django management
├── frontend/                   # Frontend application
│   ├── index.html             # Landing page
│   ├── search.html            # Bus search
│   ├── dashboard.html         # User dashboard
│   ├── admin.html             # Admin panel
│   ├── css/                   # Styles
│   └── js/                    # JavaScript
├── ml-models/                  # Trained ML models
├── datasets/                   # Training data
├── requirements.txt           # Python dependencies
├── setup_project.py           # Initial data setup
└── README.md                  # Documentation
```

## Key Features

### 🤖 AI/ML Integration
- **Dynamic Pricing**: Real-time price optimization
- **Fraud Detection**: Advanced security algorithms
- **Demand Forecasting**: Predictive analytics

### 🎯 Core Functionality
- **User Authentication**: Secure login/registration
- **Bus Search**: Advanced filtering and sorting
- **Seat Selection**: Interactive seat maps
- **Booking Management**: Complete booking lifecycle
- **Payment Integration**: Secure payment processing
- **Admin Dashboard**: Comprehensive analytics

### 📊 Analytics & Reporting
- **Revenue Tracking**: Real-time revenue metrics
- **Occupancy Analysis**: Bus utilization insights
- **Customer Analytics**: User behavior patterns
- **Fraud Monitoring**: Security threat detection

## API Endpoints

### Authentication
- `POST /api/auth/login/` - User login
- `POST /api/auth/register/` - User registration
- `POST /api/auth/logout/` - User logout

### Search & Booking
- `POST /api/search/buses/` - Search available buses
- `POST /api/pricing/calculate/` - Calculate dynamic price
- `POST /api/booking/create/` - Create booking
- `GET /api/booking/my_bookings/` - Get user bookings

### Admin
- `GET /api/admin/stats/` - System statistics
- `GET /api/admin/demand_analytics/` - Demand analytics
- `POST /api/admin/update_pricing_rule/` - Update pricing rules

### Fraud Detection
- `POST /api/fraud/check/` - Analyze booking for fraud

## Testing

### Backend Tests
```bash
cd backend
python manage.py test
```

### Frontend Testing
Open browser developer tools and check console for errors.

## Development

### Running ML Pipeline
```bash
cd "bus ticket ai"
python dynamic_pricing_ml_pipeline.py
```

### Adding New Features
1. Backend: Add models in `core/models.py`
2. API: Add endpoints in `api/views.py`
3. Frontend: Add UI components and JavaScript logic

## Troubleshooting

### Common Issues

**1. Django Migration Errors**
```bash
# Delete database and re-migrate
rm backend/db.sqlite3
python manage.py makemigrations
python manage.py migrate
```

**2. CORS Issues**
Ensure `corsheaders` is installed and configured in settings.

**3. ML Model Loading**
Check that model files exist in `ml-models/` directory.

**4. Frontend Not Loading**
Check browser console for JavaScript errors and ensure API base URL is correct.

### Debug Mode
Enable Django debug mode in settings:
```python
DEBUG = True
```

### Logging
Check Django logs in `logs/django.log` for detailed error information.

## Production Deployment

### Environment Variables
Create `.env` file:
```bash
DJANGO_SECRET_KEY=your-secret-key
DEBUG=False
DATABASE_URL=postgresql://user:password@localhost/dbname
```

### Static Files
```bash
python manage.py collectstatic
```

### Database
Use PostgreSQL for production:
```bash
pip install psycopg2-binary
```

## Support

For issues and questions:
1. Check the troubleshooting section
2. Review the API documentation
3. Check Django admin for data issues
4. Verify ML model files are present

## Next Steps

1. **Customize**: Modify routes, agencies, and pricing rules
2. **Extend**: Add new features and ML models
3. **Deploy**: Set up production environment
4. **Monitor**: Track performance and user metrics

---

**Happy Coding! 🚀**
