# SmartBus AI - Clean Project Structure

## 📁 Project Root

```
bus ticket ai/
├── 📄 .env                     # Environment variables
├── 📄 .env.example             # Environment template
├── 📄 .pre-commit-config.yaml  # Git pre-commit hooks
├── 📄 README.md                # Project documentation
├── 📄 manage.py                # Django management script
├── 📄 requirements.txt         # Python dependencies
├── 📄 dynamic_pricing_ml_pipeline.py # Main ML pipeline
├── 📁 backend/                 # Django backend application
├── 📁 config/                  # Configuration files
├── 📁 core/                    # Core application logic
├── 📁 datasets/                # Data files
├── 📁 docs/                    # Documentation
│   ├── 📄 DEPLOYMENT.md
│   ├── 📄 ENVIRONMENT.md
│   └── 📄 SETUP.md
├── 📁 frontend/                # Frontend application
│   ├── 📄 admin.html           # Admin dashboard
│   ├── 📄 dashboard.html       # User dashboard
│   ├── 📄 index.html          # Landing page
│   ├── 📄 login.html          # Login page
│   ├── 📄 register.html       # Registration page
│   ├── 📄 search.html         # Bus search results
│   ├── 📁 css/                # Stylesheets
│   │   ├── 📄 auth.css        # Authentication pages styles
│   │   └── 📄 landing.css    # Landing page styles
│   └── 📁 js/                # JavaScript files
│       ├── 📄 admin.js        # Admin functionality
│       ├── 📄 api.js          # API integration
│       ├── 📄 auth-pages.js   # Authentication logic
│       ├── 📄 dashboard.js    # Dashboard functionality
│       ├── 📄 landing.js      # Landing page interactions
│       ├── 📄 main.js         # Common utilities
│       └── 📄 search.js       # Search functionality
├── 📁 ml-models/              # Trained ML models
├── 📁 scripts/                # Utility scripts
│   ├── 📄 setup_env.bat       # Windows environment setup
│   ├── 📄 setup_env.sh       # Linux/Mac environment setup
│   ├── 📄 setup_project.py    # Project initialization
│   ├── 📄 start_servers.bat  # Windows server startup
│   ├── 📄 start_servers.ps1  # PowerShell server startup
│   └── 📄 validate_env.py    # Environment validation
├── 📁 static/                 # Static assets
└── 📁 venv/                   # Virtual environment
```

## 🎯 Key Files & Their Purpose

### 🏠 **Frontend Pages**
- **`index.html`** - Main landing page with AI branding
- **`login.html`** - User authentication
- **`register.html`** - New user registration
- **`dashboard.html`** - User dashboard
- **`admin.html`** - Admin dashboard
- **`search.html`** - Bus search results

### 🎨 **Stylesheets**
- **`css/landing.css`** - Landing page & components styles
- **`css/auth.css`** - Login/Register page styles

### 📜 **JavaScript**
- **`js/landing.js`** - Landing page interactions
- **`js/auth-pages.js`** - Authentication logic
- **`js/admin.js`** - Admin dashboard functionality
- **`js/dashboard.js`** - User dashboard functionality
- **`js/search.js`** - Search functionality
- **`js/api.js`** - API integration layer
- **`js/main.js`** - Common utilities

### 🛠 **Backend**
- **`backend/`** - Django application
- **`manage.py`** - Django management commands
- **`config/`** - Django settings and configuration
- **`core/`** - Core application logic

### 🤖 **Machine Learning**
- **`dynamic_pricing_ml_pipeline.py`** - Main ML pipeline
- **`ml-models/`** - Trained models and artifacts
- **`datasets/`** - Training and test data

### 📚 **Documentation**
- **`docs/`** - All documentation files
- **`README.md`** - Project overview and setup

### ⚙ **Scripts & Configuration**
- **`scripts/`** - Setup and utility scripts
- **`.env`** - Environment variables
- **`requirements.txt`** - Python dependencies

## 🚀 Clean Architecture Benefits

✅ **No Conflicts** - Removed duplicate CSS/JS files
✅ **Organized Structure** - Logical folder organization
✅ **Clear Separation** - Frontend, backend, ML, docs separated
✅ **Scalable** - Easy to add new features
✅ **Maintainable** - Clear file locations and purposes
✅ **Production Ready** - Professional project structure

## 🔄 Authentication Flow

```
Landing Page (index.html)
    ↓
Register (register.html) → Login (login.html)
    ↓
Role-based Redirect:
    • Admin → admin.html
    • User → dashboard.html
```

## 📦 Dependencies

- **Frontend**: HTML5, CSS3, JavaScript (ES6+)
- **Backend**: Django, Python 3.8+
- **ML**: scikit-learn, pandas, numpy
- **Styling**: Custom CSS with modern design system
- **Icons**: Font Awesome 6.4.0
- **Fonts**: Google Fonts (Poppins, Inter)

This structure ensures a clean, maintainable, and scalable codebase for the SmartBus AI platform.
